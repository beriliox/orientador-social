FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/
COPY api/ api/
COPY migraciones/ migraciones/
COPY alembic.ini .
COPY docs/corpus/ docs/corpus/

# Usuario sin privilegios; los volúmenes heredan este dueño
RUN useradd --create-home --uid 10001 app && mkdir chroma_db logs && chown app:app chroma_db logs
USER app

EXPOSE 8000

HEALTHCHECK --interval=5s --timeout=3s --start-period=120s --retries=3 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/salud')"

# Al arrancar: crea las tablas, indexa lo nuevo del corpus y sirve la API.
# Si no se puede indexar (sin clave o sin cuota), la API arranca igual y responde 503.
CMD ["sh", "-c", "alembic upgrade head && { python -m src.rag_indexer || echo 'AVISO: no se pudo indexar el corpus'; } && exec uvicorn api.main:app --host 0.0.0.0 --port 8000"]
