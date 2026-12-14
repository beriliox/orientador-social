"""El servidor de la interfaz solo reenvía a la API. Sin red."""
import io
import json
import urllib.error
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from frontend import main as interfaz

CABECERA = "X-Codigo-Historial"
WEB = Path(interfaz.__file__).parent / "web" / "src"


class Respuesta(io.BytesIO):
    status = 200


@pytest.fixture
def api(monkeypatch):
    """Reemplaza urlopen y anota lo que se le envía a la API."""
    visto = {"respuesta": Respuesta(b'{"ok": true}')}

    def urlopen(peticion, timeout):
        visto.update(url=peticion.full_url, metodo=peticion.get_method(), cabeceras=dict(peticion.header_items()),
                     cuerpo=peticion.data)
        if isinstance(visto["respuesta"], Exception):
            raise visto["respuesta"]
        visto["respuesta"].seek(0)
        return visto["respuesta"]

    monkeypatch.setattr(interfaz.urllib.request, "urlopen", urlopen)
    return visto


@pytest.fixture
def cliente():
    return TestClient(interfaz.app)


def test_la_pregunta_va_en_el_cuerpo_y_el_codigo_en_la_cabecera(api, cliente):
    r = cliente.post("/consultas", json={"pregunta": "¿tramo B?"}, headers={CABECERA: "AAAA-BBBB-CCCC"})
    assert r.status_code == 200 and api["url"].endswith("/consultas") and api["metodo"] == "POST"
    assert json.loads(api["cuerpo"]) == {"pregunta": "¿tramo B?"}
    assert api["cabeceras"]["X-codigo-historial"] == "AAAA-BBBB-CCCC"


@pytest.mark.parametrize("metodo, ruta", [("get", "/historial"), ("delete", "/historial"),
                                          ("get", "/fuentes/fonasa.txt/1")])
def test_reenvia_con_el_mismo_metodo_y_ruta(api, cliente, metodo, ruta):
    getattr(cliente, metodo)(ruta)
    assert api["metodo"] == metodo.upper() and api["url"].endswith(ruta)


def test_un_error_de_la_api_llega_sin_cambios(api, cliente):
    cuerpo = {"codigo": "no_encontrado", "mensaje": "No existe."}
    api["respuesta"] = urllib.error.HTTPError("http://api", 404, "x", {}, io.BytesIO(json.dumps(cuerpo).encode()))
    r = cliente.get("/historial", headers={CABECERA: "AAAA-AAAA-AAAA"})
    assert r.status_code == 404 and r.json() == cuerpo


def test_sin_api_responde_502(api, cliente):
    api["respuesta"] = OSError("sin red")
    assert cliente.get("/historial").json()["codigo"] == "api_no_disponible"


def test_la_pagina_no_inserta_texto_ajeno_como_html():
    codigo = "".join(p.read_text(encoding="utf-8") for p in WEB.rglob("*.tsx"))
    assert codigo and "innerHTML" not in codigo and "dangerouslySetInnerHTML" not in codigo
