"""Conexión a la base de datos del historial (PostgreSQL)."""
import os

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import Session

from src import config  # noqa: F401  (carga el .env)


def url_bd():
    """Por omisión, el Postgres de compose.yml visto desde tu equipo (127.0.0.1:5433). Dentro de Compose la API
    recibe POSTGRES_HOST=db. DATABASE_URL, si existe, manda sobre lo demás."""
    directa = os.getenv("DATABASE_URL")
    if directa:  # SQLAlchemy necesita saber que el driver es psycopg 3
        return directa.replace("postgresql://", "postgresql+psycopg://", 1)
    return URL.create(
        "postgresql+psycopg", username=os.getenv("POSTGRES_USER", "orientador"), password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"), port=int(os.getenv("POSTGRES_PORT", "5433")),
        database=os.getenv("POSTGRES_DB", "orientador"))


def crear_motor(url=None):
    url = url or url_bd()
    # si Postgres no está, falla en 5 s en vez de dejar la petición colgada
    espera = {"connect_timeout": 5} if str(url).startswith("postgresql") else {}
    return create_engine(url, pool_pre_ping=True, connect_args=espera)


_motor = None


def abrir_sesion():
    """Dependencia de FastAPI. El motor se crea la primera vez; la sesión no se conecta hasta la primera consulta."""
    global _motor
    if _motor is None:
        _motor = crear_motor()
    with Session(_motor) as sesion:
        yield sesion
