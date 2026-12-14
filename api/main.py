"""La capa HTTP: valida, llama a la cadena y devuelve su resultado.

    uvicorn api.main:app --reload        documentación en http://127.0.0.1:8000/docs
"""
import logging
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Path
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api import errores
from api.errores import error
from api.esquemas import (Consulta, ErrorRespuesta, Fuente, HistorialCreado, HistorialVisto, NuevoHistorial,
                          Respuesta)
from src import bd, config, historial, rag_cadena
from src.rag_indexer import buscar_fuente

app = FastAPI(
    title="Orientador Social",
    version="1.0.0",
    description="Orienta sobre Fonasa, el Registro Social de Hogares y beneficios sociales, con sus fuentes. "
    "No realiza trámites ni indica si una persona tiene derecho a un beneficio.",
)
errores.registrar(app)
logger = logging.getLogger("orientador")

FALLAS = {codigo: {"model": ErrorRespuesta} for codigo in (404, 422, 500, 503, 504)}
FALLAS_HISTORIAL = {codigo: {"model": ErrorRespuesta} for codigo in (404, 422, 500, 503)}
NO_EXISTE = "No existe un historial con ese codigo: 0 consultas."

Sesion = Annotated[Session, Depends(bd.abrir_sesion)]
# el código va en una cabecera y no en la dirección: las direcciones quedan en los registros de acceso
FORMATO = r"^[A-Za-z0-9]{4}-[A-Za-z0-9]{4}-[A-Za-z0-9]{4}$"
AYUDA = "Código del historial, como AAAA-AAAA-AAAA."
CodigoObligatorio = Annotated[str, Header(alias="X-Codigo-Historial", pattern=FORMATO, description=AYUDA)]
CodigoOpcional = Annotated[str | None, Header(alias="X-Codigo-Historial", pattern=FORMATO, description=AYUDA)]


def obtener_recursos():
    """(índice, modelo). En None los crea la cadena al usarlos; las pruebas los reemplazan por falsos."""
    return None, None


@app.get("/salud", tags=["sistema"], summary="Comprobar el servicio")
def salud():
    return {"estado": "ok", "modelo_chat": config.MODELO_CHAT, "modelo_embeddings": config.MODELO_EMBEDDINGS}


@app.post("/consultas", response_model=Respuesta, response_model_exclude_none=True, responses=FALLAS,
          tags=["consultas"], summary="Consultar sobre trámites y beneficios")
def consultar(consulta: Consulta, recursos: Annotated[tuple, Depends(obtener_recursos)], sesion: Sesion,
              codigo: CodigoOpcional = None):
    """Con un código de historial, además guarda la consulta y usa las anteriores como memoria:
    se puede preguntar "¿y si gano 900 mil?"."""
    turnos, con_base = [], codigo is not None
    if codigo:
        try:
            if not historial.existe(sesion, codigo):  # antes del modelo: un código errado no gasta cuota
                raise HTTPException(404, NO_EXISTE)
            turnos = historial.ultimos_turnos(sesion, codigo)
        except SQLAlchemyError as falla:  # sin base se responde igual, solo que no se guarda
            sesion.rollback()
            logger.error("historial no disponible: %s", type(falla).__name__)
            con_base = False
    r = rag_cadena.responder(consulta.pregunta, *recursos, turnos=turnos)
    fuentes = [f"[{n}] {f}" for n, f in r.fuentes]
    guardada = False if codigo else None
    if con_base:
        try:
            guardada = historial.guardar_consulta(sesion, codigo, consulta.pregunta, r.respuesta, fuentes, r.trace_id)
        except SQLAlchemyError as falla:
            sesion.rollback()
            logger.error("no se guardo la consulta: %s", type(falla).__name__)
    return Respuesta(respuesta=r.respuesta, fuentes=fuentes, estado=r.estado, ruta=r.ruta,
                     herramientas=r.calculos or None, trace_id=r.trace_id, guardada=guardada)


@app.post("/historiales", status_code=201, response_model=HistorialCreado, responses=FALLAS_HISTORIAL,
          tags=["historial"], summary="Crear un historial con un alias y consentimiento")
def crear_historial(nuevo: NuevoHistorial, sesion: Sesion):
    """No pide RUT, correo ni contraseña. El código devuelto se muestra una sola vez."""
    try:
        codigo = historial.crear_historial(sesion, nuevo.alias, nuevo.consentimiento)
    except historial.SinConsentimiento as falta:
        return error(422, "consentimiento_requerido", str(falta))
    return HistorialCreado(alias=historial.ver_historial(sesion, codigo)["alias"], codigo=codigo)


@app.get("/historial", response_model=HistorialVisto, responses=FALLAS_HISTORIAL, tags=["historial"],
         summary="Ver el historial de un código")
def ver_historial(sesion: Sesion, codigo: CodigoObligatorio):
    visto = historial.ver_historial(sesion, codigo)
    if visto is None:
        raise HTTPException(404, NO_EXISTE)
    return visto


@app.delete("/historial", response_model=HistorialVisto, responses=FALLAS_HISTORIAL, tags=["historial"],
            summary="Borrar las consultas de un historial")
def borrar_historial(sesion: Sesion, codigo: CodigoObligatorio):
    """Borra las consultas. El alias y el código se conservan."""
    if not historial.borrar_historial(sesion, codigo):
        raise HTTPException(404, NO_EXISTE)
    return historial.ver_historial(sesion, codigo)


@app.get("/fuentes/{archivo}/{numero}", response_model=Fuente, tags=["fuentes"],
         responses={404: {"model": ErrorRespuesta}, 422: {"model": ErrorRespuesta}},
         summary="Leer la sección del corpus que cita una respuesta")
def consultar_fuente(
    archivo: Annotated[str, Path(pattern=r"^[\w-]+\.txt$", examples=["fonasa.txt"])],
    numero: Annotated[int, Path(ge=1, examples=[1])],
):
    seccion = buscar_fuente(archivo, numero)
    if seccion is None:
        raise HTTPException(404, f"No existe la seccion {numero} de {archivo}.")
    return Fuente(fuente=seccion.metadata["fuente"], texto=seccion.page_content)
