#!/usr/bin/env python3
"""Crea la base Kiril en SQL Server si no existe (Docker local / CI / primer arranque).

Si la base ya está disponible (Azure SQL) no hace nada.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from sqlalchemy.engine.url import make_url

from app.core.config import settings

_RETRIES = 45
_SLEEP_SECONDS = 2


def _query_first(url, key: str, default: str) -> str:
    raw = url.query.get(key, default)
    if isinstance(raw, (list, tuple)):
        return str(raw[0]) if raw else default
    return str(raw) if raw is not None else default


def _odbc_master(url) -> str:
    driver = _query_first(url, "driver", "ODBC Driver 18 for SQL Server")
    encrypt = _query_first(url, "Encrypt", "yes")
    trust = _query_first(url, "TrustServerCertificate", "yes")
    port = url.port or 1433
    return (
        f"DRIVER={{{driver}}};"
        f"SERVER={url.host},{port};"
        f"DATABASE=master;"
        f"UID={url.username};"
        f"PWD={url.password};"
        f"Encrypt={encrypt};"
        f"TrustServerCertificate={trust}"
    )


def _database_exists(cursor, name: str) -> bool:
    cursor.execute("SELECT DB_ID(?)", name)
    row = cursor.fetchone()
    return row is not None and row[0] is not None


def main() -> None:
    if settings.ENVIRONMENT == "production":
        print("ensure_mssql_database: omitido (production — la base ya existe en Azure SQL)")
        return

    if not settings.DATABASE_URL.startswith("mssql"):
        print("ensure_mssql_database: omitido (no es SQL Server)")
        return

    import pyodbc

    url = make_url(settings.DATABASE_URL)
    db_name = url.database
    if not db_name:
        raise SystemExit("DATABASE_URL de SQL Server no incluye nombre de base")
    if not db_name.replace("_", "").isalnum():
        raise SystemExit(f"Nombre de base no permitido: {db_name}")

    last_error = None
    for attempt in range(1, _RETRIES + 1):
        try:
            conn = pyodbc.connect(_odbc_master(url), timeout=5, autocommit=True)
            try:
                cursor = conn.cursor()
                if not _database_exists(cursor, db_name):
                    cursor.execute(f"CREATE DATABASE [{db_name}]")
                    print(f"ensure_mssql_database: creada {db_name}")
                else:
                    print(f"ensure_mssql_database: {db_name} ya existe")
                return
            finally:
                conn.close()
        except Exception as exc:  # noqa: BLE001 — reintento de arranque
            last_error = exc
            print(f"ensure_mssql_database: intento {attempt}/{_RETRIES} — {exc}")
            time.sleep(_SLEEP_SECONDS)

    raise SystemExit(f"No se pudo preparar SQL Server: {last_error}")


if __name__ == "__main__":
    main()
