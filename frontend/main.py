"""Sirve la página de React y reenvía sus peticiones a la API (así el navegador habla con un solo origen).

    API_URL=http://127.0.0.1:8000 uvicorn frontend.main:app --port 8080
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header
from fastapi import Path as EnRuta
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

API_URL = os.environ.get("API_URL", "http://api:8000")  # dentro de Compose es el nombre del servicio
app = FastAPI(title="Orientador Social - interfaz")

SIN_API = {"codigo": "api_no_disponible", "mensaje": "No se pudo contactar a la API."}
CodigoHistorial = Annotated[str | None, Header(alias="X-Codigo-Historial")]


def reenviar(metodo, ruta, cuerpo=None, codigo=None):
    """Devuelve lo que respondió la API, con su estado. El código del historial viaja en una cabecera."""
    cabeceras = {"Content-Type": "application/json"}
    if codigo:
        cabeceras["X-Codigo-Historial"] = codigo
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    peticion = urllib.request.Request(API_URL + ruta, data=datos, headers=cabeceras, method=metodo)
    try:
        with urllib.request.urlopen(peticion, timeout=60) as r:  # el modelo puede tardar
            return JSONResponse(json.loads(r.read()), status_code=r.status)
    except urllib.error.HTTPError as e:
        return JSONResponse(json.loads(e.read()), status_code=e.code)
    except OSError:
        return JSONResponse(SIN_API, status_code=502)


@app.get("/salud")
def salud():
    return {"estado": "ok", "api": API_URL}


# La pregunta va en el cuerpo y no en la dirección: las direcciones quedan en los registros de acceso
@app.post("/consultas")
def consultar(datos: dict, x_codigo_historial: CodigoHistorial = None):
    return reenviar("POST", "/consultas", datos, x_codigo_historial)


@app.post("/historiales")
def crear_historial(datos: dict):
    return reenviar("POST", "/historiales", datos)


@app.get("/historial")
def ver_historial(x_codigo_historial: CodigoHistorial = None):
    return reenviar("GET", "/historial", codigo=x_codigo_historial)


@app.delete("/historial")
def borrar_historial(x_codigo_historial: CodigoHistorial = None):
    return reenviar("DELETE", "/historial", codigo=x_codigo_historial)


@app.get("/fuentes/{archivo}/{numero}")
def ver_fuente(archivo: Annotated[str, EnRuta(pattern=r"^[\w-]+\.txt$")], numero: int):
    return reenviar("GET", f"/fuentes/{archivo}/{numero}")


# La página compilada (npm run build). Va al final para no tapar las rutas de arriba.
app.mount("/", StaticFiles(directory=Path(__file__).parent / "web" / "dist", html=True, check_dir=False), name="web")
