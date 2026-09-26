"""Configuración compartida MCP Aliseda."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class SqlConfig:
    host: str
    port: int
    user: str
    password: str
    driver: str
    encrypt: str
    trust_server_certificate: str

    @property
    def odbc_string(self) -> str:
        return (
            f"DRIVER={{{self.driver}}};"
            f"SERVER={self.host},{self.port};"
            f"UID={self.user};PWD={self.password};"
            f"Encrypt={self.encrypt};"
            f"TrustServerCertificate={self.trust_server_certificate}"
        )


_DRIVER_FALLBACKS = (
    "ODBC Driver 18 for SQL Server",
    "ODBC Driver 17 for SQL Server",
)


def resolve_odbc_driver(preferred: str, installed: list[str] | None = None) -> str:
    """Usa el driver pedido si está; si no, 18 y luego 17 (imagen MDP Windows)."""
    names = list(installed) if installed is not None else _installed_odbc_drivers()
    if not names:
        return preferred
    if preferred in names:
        return preferred
    for candidate in _DRIVER_FALLBACKS:
        if candidate in names:
            return candidate
    return preferred


def _installed_odbc_drivers() -> list[str]:
    try:
        import pyodbc
    except ImportError:
        return []
    return list(pyodbc.drivers())


@lru_cache
def sql_config() -> SqlConfig:
    preferred = os.getenv("MSSQL_DRIVER", "ODBC Driver 18 for SQL Server")
    return SqlConfig(
        host=os.getenv("MSSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MSSQL_PORT", "1433")),
        user=os.getenv("MSSQL_USER", "sa"),
        password=os.getenv("MSSQL_PASSWORD", ""),
        driver=resolve_odbc_driver(preferred),
        encrypt=os.getenv("MSSQL_ENCRYPT", "yes"),
        trust_server_certificate=os.getenv("MSSQL_TRUST_SERVER_CERTIFICATE", "yes"),
    )


def db_name(key: str, default: str) -> str:
    return os.getenv(key, default)
