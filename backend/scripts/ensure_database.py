#!/usr/bin/env python3
"""Prepara la base de datos de Kiril antes de las migraciones.

- PostgreSQL (por defecto en local / ZGX): espera a que el servidor acepte
  conexiones y crea la base si no existe.
- SQL Server: delega en ensure_mssql_database.py (compatibilidad con el stack Azure).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import make_url

from app.core.config import settings

_RETRIES = 45
_SLEEP_SECONDS = 2


def _ensure_postgres() -> None:
    url = make_url(settings.DATABASE_URL)
    db_name = url.database
    if not db_name:
        raise SystemExit("DATABASE_URL de PostgreSQL no incluye nombre de base")
    if not db_name.replace("_", "").isalnum():
        raise SystemExit(f"Nombre de base no permitido: {db_name}")

    admin_url = url.set(database="postgres")
    last_error: Exception | None = None
    for attempt in range(1, _RETRIES + 1):
        try:
            engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
            try:
                with engine.connect() as conn:
                    exists = conn.execute(
                        text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": db_name}
                    ).scalar()
                    if exists:
                        print(f"ensure_database: {db_name} ya existe")
                    else:
                        conn.execute(text(f'CREATE DATABASE "{db_name}"'))
                        print(f"ensure_database: creada {db_name}")
                return
            finally:
                engine.dispose()
        except Exception as exc:  # noqa: BLE001 — reintento de arranque
            last_error = exc
            print(f"ensure_database: intento {attempt}/{_RETRIES} — {exc}")
            time.sleep(_SLEEP_SECONDS)
    raise SystemExit(f"No se pudo preparar PostgreSQL: {last_error}")


def main() -> None:
    backend = make_url(settings.DATABASE_URL).get_backend_name()
    if backend == "postgresql":
        _ensure_postgres()
    elif backend == "mssql":
        from ensure_mssql_database import main as ensure_mssql

        ensure_mssql()
    else:
        print(f"ensure_database: omitido (motor {backend})")


if __name__ == "__main__":
    main()
