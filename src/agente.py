"""Agente: el modelo decide qué herramienta usar y Python la ejecuta, en un bucle con límite de pasos."""
import re

from langchain_core.messages import ToolMessage
from langchain_core.tools import StructuredTool, tool
from pydantic import BaseModel, Field, ValidationError

from src import prompts, servicios
from src.prevencion_prompt_inyection import detectar_inyeccion, normalizar
from src.rag_cadena import Resultado, cerrar, contexto, llamar, recuperar
from src.rag_indexer import buscar_fuente

PASOS_AGENTE = 4  # llamadas al modelo como máximo: calcular, (otra búsqueda o cálculo) y redactar
PIDE_RSH = re.compile(r"\b(rsh|registro social|calificacion socioeconomica|cse)\b")


class ArgumentosTramo(BaseModel):
    ingreso_mensual: int = Field(ge=0, le=100_000_000,
                                 description="Ingreso imponible mensual en pesos chilenos, como 600000 para '600 mil'.")
    cargas: int = Field(default=0, ge=0, le=20, description="Numero de cargas familiares; 0 si no se menciona.")


@tool(args_schema=ArgumentosTramo)
def calcular_tramo_fonasa(ingreso_mensual: int, cargas: int = 0) -> str:
    """Calcula el tramo de Fonasa (B, C o D) segun el ingreso imponible mensual y el numero de cargas."""
    return servicios.explicar_tramo_fonasa(ingreso_mensual, cargas)


class ArgumentosIngreso(BaseModel):
    ingreso_hogar: int = Field(ge=0, le=1_000_000_000, description="Suma de los ingresos mensuales del hogar, en pesos.")
    integrantes: int = Field(ge=1, le=30, description="Numero de personas que viven en el hogar.")


@tool(args_schema=ArgumentosIngreso)
def calcular_ingreso_por_integrante(ingreso_hogar: int, integrantes: int) -> str:
    """Divide el ingreso mensual del hogar por el numero de integrantes (ingreso per capita)."""
    return servicios.explicar_ingreso_por_integrante(ingreso_hogar, integrantes)


class ArgumentosRSH(BaseModel):
    ingreso_hogar: int = Field(ge=0, le=1_000_000_000, description="Ingreso mensual del hogar en pesos. "
                               "'600 mil', '600.000' y tambien '600,000 mil' son 600000.")
    integrantes: int = Field(default=1, ge=1, le=30, description="Personas del hogar, contando a quien pregunta: "
                             "con 3 cargas que viven con la persona son 4.")
    edades: list[int] = Field(default_factory=list, description="Solo las edades que la persona haya dicho; "
                              "nunca las inventes.")


@tool(args_schema=ArgumentosRSH)
def calcular_ingreso_corregido_rsh(ingreso_hogar: int, integrantes: int = 1, edades: list[int] | None = None) -> str:
    """Calcula el ingreso equivalente corregido del Registro Social de Hogares, la base de la calificacion."""
    return servicios.explicar_ingreso_corregido_rsh(ingreso_hogar, integrantes, edades)


HERRAMIENTAS = {h.name: h for h in [calcular_tramo_fonasa, calcular_ingreso_por_integrante]}


def ejecutar(herramientas, llamada):
    """Devuelve (texto para el modelo, resultado del cálculo o None)."""
    herramienta = herramientas.get(llamada["name"])
    if herramienta is None:
        return "Herramienta no disponible.", None
    try:
        resultado = herramienta.invoke(llamada["args"])
    except ValidationError:  # ingreso negativo, texto en vez de número, etc.
        return "No se pudo calcular: faltan datos o no son validos. Pidelos a la persona.", None
    if llamada["name"] not in HERRAMIENTAS:  # la búsqueda en el corpus
        return resultado, None
    # sin esta marca el modelo a veces copia el resultado entre corchetes, como si fuera una cita
    return (f"Resultado del calculo (no es una fuente, no lo pongas entre corchetes): {resultado}\n"
            "Ahora responde con este resultado y cita con su numero [n] el fragmento del corpus que tiene la regla.",
            resultado)


def ruta_calculo(e):
    pide = normalizar(e["original"])
    return ruta_rsh(e) if PIDE_RSH.search(pide) and "fonasa" not in pide else ruta_agente(e)


def ruta_rsh(e):
    """El tramo del RSH no se puede calcular, pero sí el ingreso corregido. La respuesta la arma Python: el modelo
    solo saca los datos de la pregunta, porque al redactar omitía el resultado."""
    regla = buscar_fuente("rsh.txt", 7)  # la sección que describe el cálculo, para citarla
    documentos = [regla] if regla else []
    modelo = e["modelo"].bind_tools([calcular_ingreso_corregido_rsh], tool_choice="any")
    salida = llamar(e, "generacion", prompts.PROMPT_AGENTE,
                    {"contexto": contexto(documentos), "pregunta": e["pregunta"]}, modelo)
    try:
        datos = salida.tool_calls[0]["args"]
        texto = calcular_ingreso_corregido_rsh.invoke(datos)
    except (IndexError, ValidationError):
        return Resultado(prompts.SIN_RESPUESTA, [], "sin_contexto")
    final = cerrar(texto + (" [1]" if documentos else ""), documentos, apoyo=[e["pregunta"], texto])
    if final.estado == "ok":
        usados = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in datos.items())
        final.calculos = [{"herramienta": calcular_ingreso_corregido_rsh.name, "resultado": f"Datos usados: {usados}."}]
    return final


def ruta_agente(e):
    documentos = []  # los fragmentos que va encontrando, numerados en orden para citarlos [n]

    def buscar_en_corpus(consulta: str) -> str:
        """Busca en las fuentes oficiales (Fonasa, Registro Social de Hogares, bonos y vivienda) los fragmentos
        que responden la consulta. Devuelve cada fragmento con su numero para citarlo, como [1]."""
        if detectar_inyeccion(consulta):  # la consulta la escribe el modelo: también pasa por el filtro
            return "Consulta no permitida."
        encontrados = recuperar(e, consulta)
        documentos.extend(d for d in encontrados if d not in documentos)
        return "\n\n".join(f"[{documentos.index(d) + 1}] {d.page_content}" for d in encontrados) or \
            "No hay fragmentos confiables para esa consulta."

    herramientas = {"buscar_en_corpus": StructuredTool.from_function(buscar_en_corpus), **HERRAMIENTAS}
    agente = e["modelo"].bind_tools(list(herramientas.values()))
    # el primer paso está obligado a calcular con Python: si se le deja elegir, a veces calcula de memoria
    calcula = e["modelo"].bind_tools(list(HERRAMIENTAS.values()), tool_choice="any")
    iniciales = buscar_en_corpus(e["pregunta"])  # la primera búsqueda no se deja al modelo: así siempre tiene la regla
    mensajes = prompts.PROMPT_AGENTE.invoke({"contexto": iniciales, "pregunta": e["pregunta"]}).to_messages()
    texto, resultados, calculos = "", [], []
    for paso in range(PASOS_AGENTE):
        with e["medicion"].medir("generacion"):
            salida = (calcula if paso == 0 else agente).invoke(mensajes)
        e["medicion"].sumar(salida)
        if not salida.tool_calls:
            texto = salida.text.strip()
            break
        mensajes.append(salida)
        for llamada in salida.tool_calls:
            para_modelo, resultado = ejecutar(herramientas, llamada)
            mensajes.append(ToolMessage(content=para_modelo, tool_call_id=llamada["id"]))
            if resultado:
                resultados.append(resultado)
                calculos.append({"herramienta": llamada["name"], "resultado": resultado})
    # sin texto: agotó los pasos pidiendo herramientas; no se devuelve un cálculo a medias
    final = cerrar(texto or prompts.SIN_RESPUESTA, documentos, apoyo=[e["pregunta"], *resultados])
    if texto and final.estado == "ok":
        final.calculos = calculos
    return final
