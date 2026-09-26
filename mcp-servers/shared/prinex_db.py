"""Búsqueda por ID Prinex en tablas SQL Server."""
from __future__ import annotations

from typing import Any

from shared.db import column_exists, fetch_all, fetch_one, table_exists
from shared.prinex import sql_like_patterns


def search_rows_by_prinex(
    database: str,
    schema: str,
    table: str,
    column: str,
    codigo_prinex: str,
    *,
    limit: int = 1,
    order_by: str | None = None,
    exact_only: bool = False,
) -> list[dict[str, Any]]:
    exact, like_full, like_suffix = sql_like_patterns(codigo_prinex)
    order = f"ORDER BY [{order_by}] DESC" if order_by else ""
    if exact_only:
        sql = f"""
        SELECT TOP ({limit}) *
        FROM [{schema}].[{table}]
        WHERE CAST([{column}] AS NVARCHAR(200)) = ?
        {order}
        """
        return fetch_all(database, sql, (exact,))
    sql = f"""
    SELECT TOP ({limit}) *
    FROM [{schema}].[{table}]
    WHERE CAST([{column}] AS NVARCHAR(200)) = ?
       OR CAST([{column}] AS NVARCHAR(200)) LIKE ?
       OR CAST([{column}] AS NVARCHAR(200)) LIKE ?
    {order}
    """
    return fetch_all(database, sql, (exact, like_full, like_suffix))


def first_match_by_sources(
    database: str,
    sources: list[tuple[str, str, str | None]],
    codigo_prinex: str,
    *,
    allow_fuzzy: bool = True,
) -> dict[str, Any] | None:
    """Prueba fuentes en orden: (schema, table, column|None)."""
    passes = [True]
    if allow_fuzzy:
        passes.append(False)
    for exact_only in passes:
        for schema, table, column in sources:
            if not table_exists(database, schema, table):
                continue
            col = column or _guess_prinex_column(database, schema, table)
            if not col:
                continue
            rows = search_rows_by_prinex(
                database, schema, table, col, codigo_prinex, limit=1, exact_only=exact_only
            )
            if rows:
                return {
                    "schema": schema,
                    "table": table,
                    "column": col,
                    "row": rows[0],
                }
    return None


def _guess_prinex_column(database: str, schema: str, table: str) -> str | None:
    for col in (
        "IdPrinex",
        "ID_PRINEX",
        "Id_Inmueble_PRINEX",
        "ID_PRINEX_UNICO",
        "CodigoPrinex",
        "Codigo",
        "CPREFERENCIA",
        "ReferenciaPrinex",
        "IdActivoPrinex",
    ):
        if column_exists(database, schema, table, col):
            return col
    return None
