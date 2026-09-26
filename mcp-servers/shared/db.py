"""Conexión y utilidades SQL Server para MCP Aliseda."""
from __future__ import annotations

import logging
import os
from typing import Any

import pyodbc

from shared.config import sql_config

logger = logging.getLogger("mcp.db")

LOGIN_TIMEOUT_S = 20
DEFAULT_QUERY_TIMEOUT_S = 90


class DatabaseError(Exception):
    pass


def _format_odbc_value(value: str) -> str:
    """Escapa valores ODBC (p. ej. BD con guiones: alssae-SAE_ALISEDA)."""
    if not value:
        return value
    return "{" + value.replace("}", "}}") + "}"


def _query_timeout_s() -> int:
    raw = os.getenv("MSSQL_QUERY_TIMEOUT", str(DEFAULT_QUERY_TIMEOUT_S))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_QUERY_TIMEOUT_S
    return max(1, value)


def _is_timeout_error(exc: BaseException) -> bool:
    text = str(exc).lower()
    return "hy008" in text or "hyt00" in text or "timeout" in text or "timed out" in text


def connect(
    database: str | None = None,
    timeout: int = LOGIN_TIMEOUT_S,
    query_timeout: int | None = None,
) -> pyodbc.Connection:
    cfg = sql_config()
    conn_str = cfg.odbc_string
    if database:
        conn_str += f";DATABASE={_format_odbc_value(database)}"
    try:
        conn = pyodbc.connect(conn_str, timeout=timeout)
    except pyodbc.Error as exc:
        logger.warning(
            "Fallo de conexión SQL host=%s database=%s: %s",
            cfg.host,
            database or "master",
            exc,
        )
        raise DatabaseError(f"No se pudo conectar a SQL Server ({database or 'master'}): {exc}") from exc
    conn.timeout = _query_timeout_s() if query_timeout is None else max(1, int(query_timeout))
    return conn


def fetch_all(database: str, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    conn = connect(database)
    query_timeout = getattr(conn, "timeout", DEFAULT_QUERY_TIMEOUT_S)
    try:
        cur = conn.cursor()
        try:
            cur.execute(sql, params)
            columns = [col[0] for col in cur.description] if cur.description else []
            rows = cur.fetchall()
        except pyodbc.Error as exc:
            logger.warning(
                "Error SQL host=%s database=%s: %s",
                sql_config().host,
                database,
                exc,
            )
            if _is_timeout_error(exc):
                raise DatabaseError(
                    f"La consulta SQL superó el tiempo máximo ({query_timeout} s) ({database}). "
                    "Reduce el perímetro o reintenta."
                ) from exc
            raise DatabaseError(f"Error SQL ({database}): {exc}") from exc
        return [dict(zip(columns, row)) for row in rows]
    finally:
        conn.close()


def fetch_one(database: str, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    rows = fetch_all(database, sql, params)
    return rows[0] if rows else None


def database_exists(database: str) -> bool:
    row = fetch_one("master", "SELECT 1 AS ok FROM sys.databases WHERE name = ?", (database,))
    return bool(row)


def database_accessible(database: str) -> bool:
    if not database_exists(database):
        return False
    row = fetch_one("master", "SELECT HAS_DBACCESS(?) AS ok", (database,))
    return bool(row and row.get("ok"))


def table_exists(database: str, schema: str, table: str) -> bool:
    """Comprueba existencia de tabla en una BD concreta."""
    row = fetch_one(
        database,
        """
        SELECT 1 AS ok
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
        """,
        (schema, table),
    )
    return bool(row)


def column_exists(database: str, schema: str, table: str, column: str) -> bool:
    row = fetch_one(
        database,
        """
        SELECT 1 AS ok
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ? AND COLUMN_NAME = ?
        """,
        (schema, table, column),
    )
    return bool(row)


def find_prinex_match_columns(database: str) -> list[tuple[str, str]]:
    """Localiza columnas candidatas para búsqueda por ID Prinex."""
    sql = f"""
    SELECT TOP 20 s.name AS schema_name, t.name AS table_name, c.name AS column_name
    FROM [{database}].sys.columns c
    JOIN [{database}].sys.tables t ON t.object_id = c.object_id
    JOIN [{database}].sys.schemas s ON s.schema_id = t.schema_id
    WHERE c.name LIKE '%Prinex%'
       OR c.name LIKE '%PRINEX%'
       OR c.name LIKE '%Codigo%'
       OR c.name LIKE '%Referencia%'
       OR c.name LIKE '%IdActivo%'
    ORDER BY
      CASE WHEN c.name LIKE '%Prinex%' THEN 0 ELSE 1 END,
      t.name
    """
    rows = fetch_all("master", sql)
    return [(f"{r['schema_name']}.{r['table_name']}", r["column_name"]) for r in rows]
