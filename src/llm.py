from functools import lru_cache

from google import genai
from google.genai.types import HttpOptions, HttpRetryOptions
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from src import config


@lru_cache(maxsize=1)
def obtener_modelo_chat():
    config.verificar_api_key()
    return ChatGoogleGenerativeAI(model=config.MODELO_CHAT, temperature=0,
                                  timeout=config.TIMEOUT_MODELO, max_retries=config.INTENTOS_MODELO)


@lru_cache(maxsize=1)
def obtener_embeddings():
    config.verificar_api_key()
    embeddings = GoogleGenerativeAIEmbeddings(model=config.MODELO_EMBEDDINGS)
    # ponytail: la clase no aplica timeout ni reintentos, así que se reemplaza su cliente del SDK.
    # Quitar cuando la clase los acepte.
    embeddings.client = genai.Client(http_options=HttpOptions(
        timeout=int(config.TIMEOUT_MODELO * 1000),
        retry_options=HttpRetryOptions(attempts=config.INTENTOS_MODELO)))
    return embeddings
