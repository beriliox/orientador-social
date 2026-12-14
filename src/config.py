import os
from pathlib import Path

from dotenv import load_dotenv


class ConfiguracionError(RuntimeError):
    """Falta una configuración obligatoria."""


RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ_PROYECTO / ".env")

# Carpetas
CARPETA_CORPUS = Path(os.getenv("CARPETA_CORPUS", RAIZ_PROYECTO / "docs" / "corpus"))
CARPETA_VECTORSTORE = Path(os.getenv("CARPETA_VECTORSTORE", RAIZ_PROYECTO / "chroma_db"))
CARPETA_LOGS = Path(os.getenv("CARPETA_LOGS", RAIZ_PROYECTO / "logs"))

# Modelos
MODELO_CHAT = os.getenv("MODELO_CHAT", "gemini-3.5-flash-lite")
MODELO_EMBEDDINGS = os.getenv("MODELO_EMBEDDINGS", "models/gemini-embedding-001")
TIMEOUT_MODELO = float(os.getenv("TIMEOUT_MODELO", "12"))  # segundos por intento
INTENTOS_MODELO = int(os.getenv("INTENTOS_MODELO", "2"))  # 1 = sin reintentos

# Recuperación
K_POR_DEFECTO = int(os.getenv("K_POR_DEFECTO", "5"))  # secciones por consulta
UMBRAL_DISTANCIA = float(os.getenv("UMBRAL_DISTANCIA", "0.65"))  # menor = más parecido

# Tarifas en USD por millón de tokens
TARIFA_ENTRADA_X1M = float(os.getenv("TARIFA_ENTRADA_X1M", "0.30"))
TARIFA_SALIDA_X1M = float(os.getenv("TARIFA_SALIDA_X1M", "2.50"))


def verificar_api_key():
    if not (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")):
        raise ConfiguracionError("No se encontró la API key: define GEMINI_API_KEY en .env")
