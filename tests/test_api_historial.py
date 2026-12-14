"""Historial por la API (CA-06 a CA-08). SQLite temporal y modelo falso: sin Postgres ni clave."""
import pytest
from dobles import TRAMOS, Indice, Modelo
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from api.main import app, obtener_recursos
from src import bd
from src.historial import Base

CABECERA = "X-Codigo-Historial"
NADIE = {CABECERA: "AAAA-AAAA-AAAA"}
TRAMITE = "¿Hasta cuánto llega el tramo B?"


@pytest.fixture
def modelo():
    return Modelo(*["Llega hasta $553.553 [1]."] * 20)


@pytest.fixture
def motor(tmp_path):
    motor = create_engine(f"sqlite:///{tmp_path / 'p.db'}")
    Base.metadata.create_all(motor)
    yield motor
    motor.dispose()


@pytest.fixture
def cliente(motor, modelo):
    def sesion():
        with Session(motor) as s:
            yield s

    app.dependency_overrides[bd.abrir_sesion] = sesion
    app.dependency_overrides[obtener_recursos] = lambda: (Indice(TRAMOS), modelo)
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def crear(cliente):
    r = cliente.post("/historiales", json={"alias": "Luna", "consentimiento": True})
    assert r.status_code == 201
    return {CABECERA: r.json()["codigo"]}


def consultar(cliente, llave=None, pregunta=TRAMITE):
    return cliente.post("/consultas", json={"pregunta": pregunta}, headers=llave)


def test_crear_consultar_ver_y_borrar(cliente):
    llave = crear(cliente)
    assert consultar(cliente, llave, "Soy 11.111.111-1, ¿tramo B?").json()["guardada"] is True
    [guardada] = cliente.get("/historial", headers=llave).json()["consultas"]
    assert guardada["pregunta"] == "Soy [rut], ¿tramo B?" and guardada["trace_id"].startswith("trace-")
    assert cliente.delete("/historial", headers=llave).json()["consultas"] == []


def test_con_historial_la_siguiente_pregunta_se_reformula(cliente, modelo):
    llave = crear(cliente)
    consultar(cliente, llave)
    consultar(cliente, llave, "¿Y el tramo B?")
    reformulacion = modelo.llamadas[2][1].content  # 0 clasifica y 1 responde la primera consulta
    assert TRAMITE in reformulacion and "<conversacion>" in reformulacion


def test_un_codigo_inexistente_no_llama_al_modelo(cliente, modelo):
    r = consultar(cliente, NADIE)
    assert r.status_code == 404 and "0 consultas" in r.json()["mensaje"] and modelo.llamadas == []
    assert cliente.get("/historial", headers=NADIE).status_code == 404
    assert cliente.delete("/historial", headers=NADIE).status_code == 404


def test_sin_codigo_no_guarda_ni_agrega_campos(cliente):
    assert "guardada" not in consultar(cliente).json()


@pytest.mark.parametrize("cuerpo, codigo", [
    ({"alias": "Luna", "consentimiento": False}, "consentimiento_requerido"),
    ({"alias": "Luna", "consentimiento": "si"}, "entrada_invalida"),
    ({"alias": "   ", "consentimiento": True}, "entrada_invalida"),
])
def test_sin_consentimiento_o_con_datos_invalidos_no_se_crea(cliente, cuerpo, codigo):
    r = cliente.post("/historiales", json=cuerpo)
    assert (r.status_code, r.json()["codigo"]) == (422, codigo)


def test_sin_base_responde_igual_y_avisa_que_no_guardo(cliente, motor):
    Base.metadata.drop_all(motor)
    assert cliente.get("/historial", headers=NADIE).json()["codigo"] == "base_no_disponible"
    r = consultar(cliente, NADIE)
    assert r.status_code == 200 and r.json()["guardada"] is False
