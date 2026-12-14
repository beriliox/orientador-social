"""La capa HTTP: valida, llama a la cadena y devuelve su resultado.

    uvicorn api.main:app --reload        documentación en http://127.0.0.1:8000/docs
"""
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path

from api import errores
from api.esquemas import Consulta, ErrorRespuesta, Fuente, Respuesta
from src import config, rag_cadena
from src.rag_indexer import buscar_fuente

app = FastAPI(
    title="Orientador Social",
    version="1.0.0",
    description="Orienta sobre Fonasa, el Registro Social de Hogares y beneficios sociales, con sus fuentes. "
    "No realiza trámites ni indica si una persona tiene derecho a un beneficio.",
)
errores.registrar(app)

FALLAS = {codigo: {"model": ErrorRespuesta} for codigo in (422, 500, 503, 504)}


def obtener_recursos():
    """(índice, modelo). En None los crea la cadena al usarlos; las pruebas los reemplazan por falsos."""
    return None, None


@app.get("/salud", tags=["sistema"], summary="Comprobar el servicio")
def salud():
    return {"estado": "ok", "modelo_chat": config.MODELO_CHAT, "modelo_embeddings": config.MODELO_EMBEDDINGS}


@app.post("/consultas", response_model=Respuesta, response_model_exclude_none=True, responses=FALLAS,
          tags=["consultas"], summary="Consultar sobre trámites y beneficios")
def consultar(consulta: Consulta, recursos: Annotated[tuple, Depends(obtener_recursos)]):
    r = rag_cadena.responder(consulta.pregunta, *recursos)
    return Respuesta(respuesta=r.respuesta, fuentes=[f"[{n}] {f}" for n, f in r.fuentes], estado=r.estado,
                     ruta=r.ruta, herramientas=r.calculos or None, trace_id=r.trace_id)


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
