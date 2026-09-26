from logging.config import fileConfig
from sqlalchemy import create_engine
from sqlalchemy import pool
from alembic import context
import os
import sys

# Agregar el directorio raíz al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import Base
from app.core.config import settings
from app.core import db_token
# Importar registro completo de modelos
import app.models  # noqa: F401

# this is the Alembic Config object
config = context.config

# Interpretar el archivo de configuración para logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Agregar el MetaData del modelo para autogeneración
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Ejecutar migraciones en modo 'offline'."""
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Ejecutar migraciones en modo 'online'.

    La URL se toma de settings, no de alembic.ini: ConfigParser interpreta '%'
    y un DATABASE_URL con password URL-encoded rompería el arranque del contenedor.
    """
    connectable = create_engine(
        db_token.prepare_url(settings.DATABASE_URL), poolclass=pool.NullPool
    )
    if db_token.uses_managed_identity(settings.DATABASE_URL):
        db_token.register_token_provider(connectable)

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
