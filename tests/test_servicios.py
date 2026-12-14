"""Cálculos de Fonasa y del Registro Social de Hogares. Sin modelo ni clave."""
import pytest

from src import rag_indexer
from src import servicios as s


@pytest.mark.parametrize("ingreso, cargas, tramo", [
    (0, 0, "B"), (553_553, 0, "B"), (553_554, 0, "C"), (808_187, 0, "C"), (808_188, 0, "D"),
    (600_000, 2, "C"), (600_000, 3, "B"), (900_000, 3, "C"), (400_000, 5, "B"),
])
def test_tramo_segun_ingreso_y_cargas(ingreso, cargas, tramo):
    assert s.tramo_fonasa(ingreso, cargas) == tramo


def test_las_reglas_siguen_siendo_las_del_corpus():
    tramos = next(d.page_content for d in rag_indexer.leer_corpus()
                  if d.metadata["fuente"].startswith("fonasa.txt, sección 1."))
    assert s.pesos(s.TOPE_B) in tramos and s.pesos(s.TOPE_C) in tramos
    assert f"con {s.CARGAS_PARA_BAJAR} o más cargas" in tramos


def test_explica_el_tramo_y_el_ingreso_por_integrante():
    assert s.explicar_tramo_fonasa(600_000).startswith(
        "Tramo C para un ingreso imponible mensual de $600.000 con 0 cargas")
    assert s.explicar_ingreso_por_integrante(1_200_000, 4).startswith(
        "Ingreso por integrante: $300.000 al mes ($1.200.000 entre 4 integrantes)")


def test_el_ingreso_corregido_reproduce_el_ejemplo_oficial():
    assert round(s.indice_necesidades(3, [35, 38, 8]), 4) == 2.4577  # página 14: $1.100.000 -> $447.578
    texto = s.explicar_ingreso_corregido_rsh(1_100_000, 3, [35, 38, 8])
    assert "Ingreso corregido: $447.578" in texto and "No puedo decirte tu tramo exacto" in texto
