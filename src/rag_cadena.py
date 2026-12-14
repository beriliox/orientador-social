"""Cadena del orientador: protege y reformula la pregunta, la clasifica y la envía a su ruta (RunnableBranch).

    python -m src.rag_cadena "¿Cómo actualizo mi hogar?"
"""
import json
import re
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

import httpx
from google.genai import errors
from langchain_core.runnables import RunnableBranch, RunnableLambda
from pydantic import BaseModel

from src import config, prompts
from src.fundamentacion import filtra_datos_internos, problemas_de_respaldo
from src.llm import obtener_modelo_chat
from src.metricas import Medicion, guardar_jsonl
from src.prevencion_prompt_inyection import detectar_inyeccion, filtrar_documentos, normalizar, ocultar_datos
from src.rag_indexer import buscar_similares, cargar_vectorstore

CITA = re.compile(r"\s*\[[\d,\s]+\]")
# Reglas que ahorran la llamada de clasificación en los casos obvios; lo demás lo decide el modelo.
# ponytail: reglas conservadoras; si dejan pasar casos al modelo, se paga una llamada, no se responde mal.
CORTESIA = {"hola", "holi", "hey", "saludos", "buenas", "buenos", "buena", "dias", "tardes", "noches", "gracias",
            "muchas", "mil", "chao", "adios", "hasta", "luego", "pronto", "ok", "vale", "perfecto", "genial",
            "por", "la", "tu", "su", "ayuda"}
INGRESO = re.compile(r"\b(gano|ganamos|gana|ganan|ingreso|ingresos|sueldo|renta|imponible)\b")
MONTO = re.compile(r"\d|\b(mil|millon|millones|lucas)\b")
PIDE_CALCULO = re.compile(r"\btramo\b|\bpor (persona|integrante|cabeza)\b|\bper capita\b")


class Clasificacion(BaseModel):
    categoria: Literal["tramite", "calculo", "reclamo", "conversacion", "fuera_de_tema"]


class ModeloNoDisponible(Exception):
    """Gemini no respondió. motivo: saturado (429 o 5xx), sin_respuesta (timeout) o rechazado (clave o modelo)."""

    def __init__(self, motivo):
        super().__init__(motivo)
        self.motivo = motivo


@dataclass
class Resultado:
    respuesta: str
    fuentes: list  # solo las citadas: [(1, "fonasa.txt, sección 1. Tramos de Fonasa"), ...]
    estado: str  # ok | sin_contexto | fuera_de_tema | bloqueada | sin_respaldo | error
    trace_id: str = ""
    ruta: str | None = None  # None si se bloqueó antes de clasificar
    calculos: list = field(default_factory=list)  # [{herramienta, resultado}]
    metricas: dict = field(default_factory=dict)


def motivo_fallo(error):
    """Recorre las causas: LangChain envuelve el error del SDK, que envuelve el de httpx."""
    while error is not None:
        if isinstance(error, errors.APIError) and error.code in (429, 500, 502, 503, 504):
            return "saturado"
        if isinstance(error, errors.APIError) and error.code in (400, 401, 403, 404):
            return "rechazado"
        if isinstance(error, (TimeoutError, httpx.TimeoutException)):
            return "sin_respuesta"
        error = error.__cause__ or error.__context__
    return None


def conversacion(turnos):
    """Turnos que sirven de memoria, sin citas ni texto sospechoso (el historial también es vía de inyección)."""
    previos = []
    for pregunta, respuesta in turnos or []:
        if detectar_inyeccion(pregunta):
            continue
        util = respuesta and respuesta != prompts.SIN_RESPUESTA and not detectar_inyeccion(respuesta)
        texto = f"Persona: {pregunta}" + (f"\nOrientador: {CITA.sub('', respuesta)}" if util else "")
        previos.append(prompts.sin_etiquetas(texto))
    return previos


def clasificar_por_reglas(original, buscada):
    palabras = re.findall(r"\w+", normalizar(original))
    if palabras and set(palabras) <= CORTESIA:
        return "conversacion"
    plana = normalizar(buscada)
    if INGRESO.search(plana) and MONTO.search(plana) and PIDE_CALCULO.search(plana):
        return "calculo"
    return None


def llamar(e, etapa, plantilla, valores, modelo=None):
    """plantilla | modelo, midiendo tiempo y tokens."""
    with e["medicion"].medir(etapa):
        salida = (plantilla | (modelo or e["modelo"])).invoke(valores)
    e["medicion"].sumar(salida)
    return salida


def recuperar(e, consulta):
    """Los fragmentos cercanos (bajo el umbral) y sin órdenes escondidas."""
    with e["medicion"].medir("busqueda"):
        pares = buscar_similares(consulta, e["indice"], e["k"])
    return filtrar_documentos([d for d, distancia in pares if distancia <= e["umbral"]])


def contexto(documentos):
    return "\n\n".join(f"[{n}] {d.page_content}" for n, d in enumerate(documentos, 1))


def cerrar(texto, documentos, apoyo=None):
    """Revisa la respuesta y deja como fuentes solo los fragmentos que cita.

    apoyo: lo que además de los fragmentos respalda cifras (pregunta y cálculos). None: la ruta no usa fuentes.
    """
    texto = texto.replace("*", "")  # el modelo usa markdown aunque se le pida texto simple
    problemas = ["fuga_interna"] if filtra_datos_internos(texto, prompts.INSTRUCCIONES) else []
    if apoyo is not None:
        fragmentos = [f"{d.metadata['fuente']} {d.page_content}" for d in documentos]
        problemas += problemas_de_respaldo(texto, [*fragmentos, *apoyo])
    if problemas:
        return Resultado(prompts.SIN_RESPUESTA, [], "sin_respaldo")
    citadas = sorted({int(n) for grupo in re.findall(r"\[([\d,\s]+)\]", texto) for n in re.findall(r"\d+", grupo)
                      if 0 < int(n) <= len(documentos)})
    return Resultado(texto, [(n, documentos[n - 1].metadata["fuente"]) for n in citadas], "ok")


# ---------- Rutas. Cada una recibe el estado de la consulta (e) y devuelve un Resultado
def ruta_fuera_de_tema(e):
    # Red de seguridad: si el clasificador se equivocó con una pregunta válida, el umbral la rescata
    documentos = recuperar(e, e["pregunta"])
    if documentos:
        e["categoria"] = "tramite"
        return ruta_rag(e, documentos)
    return Resultado(prompts.FUERA_DE_TEMA, [], "fuera_de_tema")


def ruta_conversacion(e):
    salida = llamar(e, "generacion", prompts.PROMPT_CONVERSACION,  # sin reformular: "mi nombre" sigue siendo "mi"
                    {"conversacion": "\n\n".join(e["previos"]) or "(no hay conversacion previa)",
                     "pregunta": e["original"]})
    return cerrar(salida.text.strip() or prompts.SIN_RESPUESTA, [])


def ruta_rag(e, documentos=None):  # trámite y reclamo: el mismo RAG, el reclamo con una instrucción más
    documentos = documentos or recuperar(e, e["pregunta"])
    if not documentos:  # sin contexto confiable no se llama al modelo
        return Resultado(prompts.SIN_RESPUESTA, [], "sin_contexto")
    plantilla = prompts.PROMPT_RECLAMO if e["categoria"] == "reclamo" else prompts.PROMPT_RAG
    salida = llamar(e, "generacion", plantilla, {"contexto": contexto(documentos), "pregunta": e["pregunta"]})
    return cerrar(salida.text.strip() or prompts.SIN_RESPUESTA, documentos, apoyo=[e["pregunta"]])


def ruta_calculo(e):
    from src import agente  # aquí y no arriba: agente.py usa las funciones de este módulo

    return agente.ruta_calculo(e)


RUTAS = RunnableBranch(
    (lambda e: e["categoria"] == "fuera_de_tema", RunnableLambda(ruta_fuera_de_tema)),
    (lambda e: e["categoria"] == "conversacion", RunnableLambda(ruta_conversacion)),
    (lambda e: e["categoria"] == "calculo", RunnableLambda(ruta_calculo)),
    RunnableLambda(ruta_rag),
)


def _procesar(e, turnos):
    with e["medicion"].medir("seguridad"):
        bloqueada = detectar_inyeccion(e["original"])
        previos = conversacion(turnos)
    if bloqueada:
        return Resultado(prompts.SIN_RESPUESTA, [], "bloqueada")
    e["indice"] = e["indice"] or cargar_vectorstore()
    e["modelo"] = e["modelo"] or obtener_modelo_chat()
    e["previos"], e["pregunta"] = previos, e["original"]
    if previos:  # memoria: la pregunta se reescribe para que se entienda sola
        salida = llamar(e, "reformulacion", prompts.PROMPT_REFORMULAR,
                        {"conversacion": "\n\n".join(previos), "pregunta": e["original"]})
        e["pregunta"] = prompts.sin_etiquetas(ocultar_datos(salida.text.strip())[0])[:500] or e["original"]
        if detectar_inyeccion(e["pregunta"]):  # la reescritura también pasa por el filtro
            return Resultado(prompts.SIN_RESPUESTA, [], "bloqueada")
    e["categoria"] = clasificar_por_reglas(e["original"], e["pregunta"])
    if e["categoria"] is None:
        with e["medicion"].medir("clasificacion"):
            salida = (prompts.PROMPT_CLASIFICAR | e["modelo"].with_structured_output(Clasificacion, include_raw=True)
                      ).invoke({"conversacion": "\n\n".join(previos) or "(sin conversacion previa)",
                                "pregunta": e["pregunta"]})
        e["medicion"].sumar(salida["raw"])
        # si no se puede leer, trámite: la ruta más segura, porque responde solo con el corpus
        e["categoria"] = salida["parsed"].categoria if salida["parsed"] else "tramite"
    resultado = RUTAS.invoke(e)
    resultado.ruta = e["categoria"]
    return resultado


def responder(pregunta, indice=None, modelo=None, turnos=None, k=config.K_POR_DEFECTO, umbral=None):
    """Responde una pregunta y deja una línea en el registro. turnos: [(pregunta, respuesta)] previos."""
    original = prompts.sin_etiquetas(ocultar_datos(pregunta)[0])  # RUT y correo no llegan al modelo ni al registro
    e = {"original": original, "indice": indice, "modelo": modelo, "medicion": Medicion(), "k": k,
         "umbral": config.UMBRAL_DISTANCIA if umbral is None else umbral}
    resultado = Resultado("", [], "error")
    trace_id = "trace-" + uuid.uuid4().hex[:8]
    try:
        resultado = _procesar(e, turnos)
    except Exception as error:
        motivo = motivo_fallo(error)
        if motivo:
            raise ModeloNoDisponible(motivo) from error
        raise
    finally:
        resultado.trace_id, resultado.metricas = trace_id, e["medicion"].resumen()
        guardar_jsonl({"fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"), "trace_id": trace_id,
                       "pregunta": original, "ruta": resultado.ruta, "estado": resultado.estado,
                       "fuentes": [f for _, f in resultado.fuentes],
                       "herramientas": [c["herramienta"] for c in resultado.calculos], **resultado.metricas,
                       "version_prompts": prompts.VERSION_PROMPTS})
    return resultado


def main(argumentos):
    if not argumentos:
        print('Uso: python -m src.rag_cadena "tu pregunta"')
        return 1
    try:
        r = responder(argumentos[0])
    except (ModeloNoDisponible, config.ConfiguracionError) as error:
        print(f"No se pudo responder: {error}")
        return 1
    print(r.respuesta)
    for numero, fuente in r.fuentes:
        print(f"[{numero}] {fuente}")
    print(f"\nruta={r.ruta} estado={r.estado} {json.dumps(r.metricas)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
