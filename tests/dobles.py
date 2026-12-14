"""Modelo falso: las pruebas no llaman a Gemini."""
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_core.runnables import Runnable, RunnableLambda

TRAMOS = Document(page_content="El tramo B de Fonasa llega hasta $553.553.",
                  metadata={"fuente": "fonasa.txt, sección 1. Tramos de Fonasa", "origen": "fonasa.txt", "posicion": 1})


class Indice:
    def __init__(self, *documentos, distancia=0.3):
        self.pares = [(d, distancia) for d in documentos]

    def similarity_search_with_score(self, consulta, k):
        return self.pares[:k]


class Modelo(Runnable):
    """Devuelve sus respuestas en orden y guarda lo que recibió."""

    def __init__(self, *respuestas, categoria="tramite"):
        self.respuestas, self.categoria, self.llamadas = list(respuestas), categoria, []

    def invoke(self, entrada, config=None, **kwargs):
        self.llamadas.append(entrada.to_messages() if hasattr(entrada, "to_messages") else entrada)
        respuesta = self.respuestas.pop(0)
        uso = {"input_tokens": 100, "output_tokens": 10, "total_tokens": 110}
        if isinstance(respuesta, dict):  # pide una herramienta
            return AIMessage(content="", usage_metadata=uso, tool_calls=[{**respuesta, "id": str(len(self.llamadas))}])
        return AIMessage(content=respuesta, usage_metadata=uso)

    def bind_tools(self, herramientas, **kwargs):
        return self

    def with_structured_output(self, esquema, include_raw=False):
        def clasificar(entrada):
            self.llamadas.append(entrada.to_messages())
            return {"raw": AIMessage(content=""), "parsed": esquema(categoria=self.categoria)}
        return RunnableLambda(clasificar)
