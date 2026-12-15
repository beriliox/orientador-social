"""Sirve la página de React y reenvía sus peticiones a la API (así el navegador habla con un solo origen).

    API_URL=http://127.0.0.1:8000 uvicorn frontend.main:app --port 8080
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, Request
from fastapi import Path as EnRuta
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

API_URL = os.environ.get("API_URL", "http://api:8000")  # dentro de Compose es el nombre del servicio
CONSULTAS_POR_MINUTO = int(os.environ.get("CONSULTAS_POR_MINUTO", "10"))  # por dirección IP; 0 = sin límite
app = FastAPI(title="Orientador Social - interfaz")

SIN_API = {"codigo": "api_no_disponible", "mensaje": "No se pudo contactar a la API."}
DEMASIADAS = {"codigo": "demasiadas_consultas", "mensaje": "Hiciste muchas consultas seguidas. Espera un momento."}
CodigoHistorial = Annotated[str | None, Header(alias="X-Codigo-Historial")]


VENTANA = 60  # segundos
recientes: dict[str, deque] = {}  # IP -> momentos de sus consultas; vive en memoria y se pierde al reiniciar
candado = threading.Lock()


def ip_cliente(peticion):
    """Apache agrega la IP real al final de X-Forwarded-For; lo anterior lo puede inventar quien llama."""
    reenviada = peticion.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
    return reenviada or (peticion.client.host if peticion.client else "")


def segundos_de_espera(ip):
    """Anota la consulta y devuelve 0, o cuántos segundos faltan si la IP ya llegó al límite."""
    if CONSULTAS_POR_MINUTO <= 0:
        return 0
    ahora = time.monotonic()
    with candado:
        for otra in [i for i, momentos in recientes.items() if ahora - momentos[-1] >= VENTANA]:
            del recientes[otra]  # así la memoria no crece con cada visitante
        momentos = recientes.setdefault(ip, deque())
        while momentos and ahora - momentos[0] >= VENTANA:
            momentos.popleft()
        if len(momentos) >= CONSULTAS_POR_MINUTO:
            return int(VENTANA - (ahora - momentos[0])) + 1
        momentos.append(ahora)
        return 0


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
def consultar(datos: dict, peticion: Request, x_codigo_historial: CodigoHistorial = None):
    espera = segundos_de_espera(ip_cliente(peticion))
    if espera:
        return JSONResponse(DEMASIADAS, status_code=429, headers={"Retry-After": str(espera)})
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
