"""Agente con herramientas (R3). Modelo e índice falsos."""
import json

from dobles import TRAMOS, Indice, Modelo

from src import agente, prompts, rag_cadena

TRAMO = {"name": "calcular_tramo_fonasa", "args": {"ingreso_mensual": 600000, "cargas": 0}}
PREGUNTA = "Gano 600 mil, ¿qué tramo de Fonasa soy?"


def test_el_modelo_elige_la_herramienta_y_la_respuesta_cita_la_regla(registro_temporal):
    modelo = Modelo(TRAMO, "Eres tramo C, con ingreso de $600.000 [1].")
    r = rag_cadena.responder(PREGUNTA, Indice(TRAMOS), modelo)
    assert (r.ruta, r.estado) == ("calculo", "ok")
    assert r.fuentes == [(1, TRAMOS.metadata["fuente"])]
    assert r.calculos[0]["herramienta"] == "calcular_tramo_fonasa"
    linea = json.loads((registro_temporal / "consultas.jsonl").read_text(encoding="utf-8"))
    assert linea["herramientas"] == ["calcular_tramo_fonasa"]


def test_puede_elegir_otra_herramienta():
    modelo = Modelo({"name": "calcular_ingreso_por_integrante", "args": {"ingreso_hogar": 1200000, "integrantes": 4}},
                    "Son $300.000 por persona.")
    r = rag_cadena.responder("Ganamos 1.200.000 y somos 4, ¿cuánto es por persona?", Indice(TRAMOS), modelo)
    assert r.calculos[0]["herramienta"] == "calcular_ingreso_por_integrante" and r.estado == "ok"


def test_datos_invalidos_o_herramienta_inexistente_no_rompen():
    invalida = {"name": "calcular_tramo_fonasa", "args": {"ingreso_mensual": -1}}
    assert agente.ejecutar(agente.HERRAMIENTAS, invalida)[0].startswith("No se pudo calcular")
    assert agente.ejecutar(agente.HERRAMIENTAS, {"name": "otra", "args": {}}) == ("Herramienta no disponible.", None)


def test_el_agente_tiene_un_limite_de_pasos():
    modelo = Modelo(*[TRAMO] * agente.PASOS_AGENTE)
    r = rag_cadena.responder(PREGUNTA, Indice(TRAMOS), modelo)
    assert r.respuesta == prompts.SIN_RESPUESTA and r.calculos == [] and modelo.respuestas == []


def test_el_registro_social_calcula_el_ingreso_corregido_y_cita_la_regla():
    modelo = Modelo({"name": "calcular_ingreso_corregido_rsh",
                     "args": {"ingreso_hogar": 1100000, "integrantes": 3, "edades": [35, 38, 8]}})
    r = rag_cadena.responder("Ganamos 1.100.000, ¿qué tramo del Registro Social somos? Edades 35, 38 y 8",
                             Indice(TRAMOS), modelo)
    assert r.estado == "ok" and "$447.578" in r.respuesta
    assert r.fuentes[0][1].startswith("rsh.txt, sección 7. ")
