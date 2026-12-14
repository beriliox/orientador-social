"""Alembic toma la conexión de src/bd.py (variables POSTGRES_*): así no hay claves en archivos versionados."""
from alembic import context

from src import bd
from src.historial import Base

url = context.config.get_main_option("sqlalchemy.url") or bd.url_bd()

if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    motor = bd.crear_motor(url)
    with motor.connect() as conexion:
        context.configure(connection=conexion, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
    motor.dispose()
