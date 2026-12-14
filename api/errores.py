"""Un único formato JSON para todos los errores: {"codigo", "mensaje"}."""
import logging

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from src.config import ConfiguracionError
from src.rag_cadena import ModeloNoDisponible
from src.rag_indexer import VectorStoreVacio

logger = logging.getLogger("orientador")

CODIGOS = {404: "no_encontrado", 405: "metodo_no_permitido"}


def error(estado, codigo, mensaje, headers=None, **extra):
    return JSONResponse(status_code=estado, content={"codigo": codigo, "mensaje": mensaje, **extra}, headers=headers)


async def error_http(request, exc):
    return error(exc.status_code, CODIGOS.get(exc.status_code, f"http_{exc.status_code}"), str(exc.detail))


async def entrada_invalida(request, exc):
    campos = []
    for e in exc.errors():
        partes = [p for p in e["loc"][1:] if isinstance(p, str)]  # con un JSON roto llega un número
        # privacidad: no se devuelve e["input"], que puede traer datos personales
        campos.append({"campo": ".".join(partes) or "cuerpo", "problema": e["msg"]})
    return error(422, "entrada_invalida", "La peticion no cumple el formato esperado.", campos=campos)


async def modelo_no_disponible(request, exc):
    logger.error("modelo no disponible en %s: %s", request.url.path, exc.motivo)
    if exc.motivo == "sin_respuesta":
        return error(504, "modelo_sin_respuesta", "El modelo no respondio a tiempo. Intenta de nuevo.")
    if exc.motivo == "rechazado":  # reintentar no sirve: hay que corregir la configuración
        return error(503, "modelo_no_disponible", "No se puede usar el modelo. Revisa la clave y el nombre del modelo.")
    return error(503, "modelo_saturado", "El modelo esta saturado. Intenta de nuevo en unos segundos.",
                 headers={"Retry-After": "30"})


async def sin_preparar(request, exc):  # falta indexar el corpus o la clave
    logger.error("servicio sin preparar en %s: %s", request.url.path, exc)
    codigo = "indice_no_disponible" if isinstance(exc, VectorStoreVacio) else "configuracion_incompleta"
    return error(503, codigo, str(exc))


async def base_no_disponible(request, exc):
    logger.error("base de datos en %s: %s", request.url.path, type(exc).__name__)
    return error(503, "base_no_disponible", "El historial no esta disponible en este momento.")


async def error_interno(request, exc):
    logger.error("error interno en %s: %s", request.url.path, type(exc).__name__)  # solo el tipo, sin datos
    return error(500, "error_interno", "Ocurrio un error inesperado.")


def registrar(app):
    app.add_exception_handler(HTTPException, error_http)
    app.add_exception_handler(RequestValidationError, entrada_invalida)
    app.add_exception_handler(ModeloNoDisponible, modelo_no_disponible)
    app.add_exception_handler(VectorStoreVacio, sin_preparar)
    app.add_exception_handler(ConfiguracionError, sin_preparar)
    app.add_exception_handler(SQLAlchemyError, base_no_disponible)
    app.add_exception_handler(Exception, error_interno)
