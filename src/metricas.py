"""Observabilidad: latencia por etapa, tokens, costo estimado y una línea JSON por consulta."""
import json
import time
from contextlib import contextmanager

from src import config

ARCHIVO = "consultas.jsonl"


class Medicion:
    """Lo que gasta una consulta: tiempo de cada etapa y tokens de todas sus llamadas al modelo."""

    def __init__(self):
        self.tiempos = {}
        self.entrada = self.salida = 0

    @contextmanager
    def medir(self, etapa):
        inicio = time.perf_counter()
        try:
            yield
        finally:  # una etapa que se repite (pasos del agente) acumula
            self.tiempos[etapa] = self.tiempos.get(etapa, 0) + (time.perf_counter() - inicio)

    def sumar(self, mensaje):
        uso = getattr(mensaje, "usage_metadata", None) or {}
        self.entrada += int(uso.get("input_tokens", 0))
        self.salida += int(uso.get("output_tokens", 0))

    def resumen(self):
        """El costo incluye el modelo de chat, no los embeddings."""
        costo = (self.entrada * config.TARIFA_ENTRADA_X1M + self.salida * config.TARIFA_SALIDA_X1M) / 1_000_000
        return {"tiempo_ms": {etapa: round(s * 1000, 2) for etapa, s in self.tiempos.items()},
                "tiempo_total_ms": round(sum(self.tiempos.values()) * 1000, 2),
                "tokens": {"entrada": self.entrada, "salida": self.salida},
                "costo_estimado_usd": round(costo, 6)}


def guardar_jsonl(registro, nombre=ARCHIVO):
    try:  # una falla del registro no debe romper la consulta
        config.CARPETA_LOGS.mkdir(parents=True, exist_ok=True)
        with open(config.CARPETA_LOGS / nombre, "a", encoding="utf-8") as archivo:
            archivo.write(json.dumps(registro, ensure_ascii=False, default=str) + "\n")
    except OSError as error:
        print(f"No se pudo guardar el registro: {error}")
