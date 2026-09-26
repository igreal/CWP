"""Consultas Prinex (ANT_ANPRPROPDB + ALSPX)."""
from __future__ import annotations

from typing import Any

from shared.config import db_name
from shared.db import DatabaseError, database_exists, fetch_all, fetch_one, table_exists
from shared.pii import attach_pii_stats, mask_record_with_stats, mask_records_with_stats, merge_pii_stats
from shared.prinex import sql_like_patterns
from shared.prinex_db import first_match_by_sources, search_rows_by_prinex

_CARTERA_SOURCES: dict[str, list[tuple[str, str, str | None]]] = {
    "ANT_ANPRPROPDB": [
        ("dbo", "FCONPRE", "CPREFERENCIA"),
        ("dbo", "FPREVISION", "REFERENCIA"),
        ("dbo", "FACTIVOS", None),
    ],
    "ALSPX": [
        ("dbo", "px_Arrendamientos", "Id_Inmueble_PRINEX"),
        ("dbo", "VW_INMUEBLES_QUASAR_ALISEDA", "ID_PRINEX_UNICO"),
        ("dbo", "px_historicodimensiones", "IdActivoPrinex"),
        ("dbo", "FACTIVOS", None),
    ],
}


def _query_cartera(database: str, codigo_prinex: str) -> dict[str, Any] | None:
    sources = _CARTERA_SOURCES.get(database, [("dbo", "FACTIVOS", None)])
    allow_fuzzy = database != "ANT_ANPRPROPDB"
    match = first_match_by_sources(database, sources, codigo_prinex, allow_fuzzy=allow_fuzzy)
    if not match:
        return None
    cartera, stats = mask_record_with_stats(match["row"])
    return attach_pii_stats(
        {
            "source_table": f"{match['schema']}.{match['table']}",
            "match_column": match["column"],
            "cartera": cartera,
        },
        stats,
    )


def _list_estados(database: str, codigo_prinex: str) -> tuple[list[dict[str, Any]], dict[str, int]]:
    exact, like_full, like_suffix = sql_like_patterns(codigo_prinex)

    if table_exists(database, "dbo", "FACTIVOS_ESTADO") and table_exists(database, "dbo", "FACTIVOS"):
        # Legacy: solo si existe columna Codigo
        from shared.db import column_exists

        if column_exists(database, "dbo", "FACTIVOS", "Codigo"):
            rows = fetch_all(
                database,
                """
                SELECT TOP 20 e.*
                FROM dbo.FACTIVOS_ESTADO e
                INNER JOIN dbo.FACTIVOS f ON f.Id = e.IdActivo OR f.Codigo = e.CodigoActivo
                WHERE CAST(f.Codigo AS NVARCHAR(100)) = ?
                   OR CAST(f.Codigo AS NVARCHAR(100)) LIKE ?
                   OR CAST(f.Codigo AS NVARCHAR(100)) LIKE ?
                ORDER BY e.Fecha DESC
                """,
                (exact, like_full, like_suffix),
            )
            if rows:
                masked, stats = mask_records_with_stats(rows)
                return masked, stats

    match = first_match_by_sources(
        database,
        _CARTERA_SOURCES.get(database, []),
        codigo_prinex,
        allow_fuzzy=database != "ANT_ANPRPROPDB",
    )
    if not match:
        return [], {}

    row = match["row"]
    estados = []
    for key, val in row.items():
        lk = key.lower()
        if any(token in lk for token in ("estado", "situacion", "sitjuridica", "fecsit")):
            estados.append({"campo": key, "valor": val})
    return mask_records_with_stats(estados)


def get_cartera_activo(codigo_prinex: str) -> dict[str, Any]:
    exact, _, _ = sql_like_patterns(codigo_prinex)
    carteras: dict[str, Any] = {}
    pieces: list[dict[str, Any]] = []
    for label, env_key, default_db in (
        ("aliseda", "DB_PRINEX_ALISEDA", "ALSPX"),
        ("anticipa", "DB_PRINEX_ANTICIPA", "ANT_ANPRPROPDB"),
    ):
        database = db_name(env_key, default_db)
        if not database_exists(database):
            carteras[label] = {"database": database, "available": False}
            continue
        cartera = _query_cartera(database, codigo_prinex)
        carteras[label] = {
            "database": database,
            "available": True,
            "cartera": cartera,
        }
        if cartera:
            pieces.append(cartera)
    return attach_pii_stats({"codigo_prinex": exact, "carteras": carteras}, merge_pii_stats(*pieces))


def list_estados_activo(codigo_prinex: str) -> dict[str, Any]:
    exact, _, _ = sql_like_patterns(codigo_prinex)
    estados: dict[str, Any] = {}
    found_any = False
    merged: dict[str, int] = {}
    for label, env_key, default_db in (
        ("aliseda", "DB_PRINEX_ALISEDA", "ALSPX"),
        ("anticipa", "DB_PRINEX_ANTICIPA", "ANT_ANPRPROPDB"),
    ):
        database = db_name(env_key, default_db)
        if not database_exists(database):
            estados[label] = {"database": database, "available": False, "estados": []}
            continue
        items, stats = _list_estados(database, codigo_prinex)
        found_any = found_any or bool(items)
        estados[label] = {
            "database": database,
            "available": True,
            "estados": items,
        }
        merged = merge_pii_stats(merged, stats)
    payload: dict[str, Any] = {"codigo_prinex": exact, "estados_por_cartera": estados}
    if not found_any:
        payload["message"] = "Sin estados de cartera para el activo indicado."
    return attach_pii_stats(payload, merged)


def get_tenant_contract(codigo_prinex: str) -> dict[str, Any]:
    """Contrato de alquiler / ex-tenant desde Prinex y GDP."""
    exact, like_full, like_suffix = sql_like_patterns(codigo_prinex)
    contrato: dict[str, Any] | None = None
    contrato_stats: dict[str, int] = {}
    source: str | None = None

    database = db_name("DB_PRINEX_ALISEDA", "ALSPX")
    if database_exists(database) and table_exists(database, "dbo", "px_Arrendamientos"):
        row = fetch_one(
            database,
            """
            SELECT TOP 1 *
            FROM dbo.px_Arrendamientos
            WHERE CAST(Id_Inmueble_PRINEX AS NVARCHAR(200)) = ?
               OR CAST(Id_Inmueble_PRINEX AS NVARCHAR(200)) LIKE ?
               OR CAST(Id_Inmueble_PRINEX AS NVARCHAR(200)) LIKE ?
            ORDER BY Fecha_Inicio_Contrato DESC
            """,
            (exact, like_full, like_suffix),
        )
        if row:
            contrato, contrato_stats = mask_record_with_stats(row)
            source = f"{database}.dbo.px_Arrendamientos"

    if not contrato:
        gdp_db = db_name("DB_GDP", "ALS_GDP")
        if database_exists(gdp_db):
            inm = fetch_one(
                gdp_db,
                """
                SELECT TOP 1
                    CONTRATO_ALQUILER,
                    FECHA_CONTRATO_ALQUILER,
                    FECHA_FIN_ALQUILER,
                    FECHA_FIN_CONTRATO,
                    PRECIO_ALQUILER,
                    RENTA_ACTUAL,
                    RECIBOS_IMPAGADOS,
                    IMPORTE_TOTAL_MORA,
                    NUMERO_IMPAGOS_REALES,
                    ID_TIPO_CONTRATO_ALQUILER,
                    ID_SPECIAL_CASE,
                    ID_SPECIAL_CASE_CONTRATO,
                    ESTADO_CONTRATO_ALQUILER,
                    DEUDA_ALQUILER
                FROM dbo.INMUEBLE
                WHERE CAST(ID_PRINEX AS NVARCHAR(200)) = ?
                   OR CAST(ID_PRINEX AS NVARCHAR(200)) LIKE ?
                   OR CAST(ID_PRINEX AS NVARCHAR(200)) LIKE ?
                """,
                (exact, like_full, like_suffix),
            )
            if inm and any(inm.get(k) for k in ("CONTRATO_ALQUILER", "PRECIO_ALQUILER", "RENTA_ACTUAL")):
                contrato, contrato_stats = mask_record_with_stats(inm)
                source = f"{gdp_db}.dbo.INMUEBLE"

    return attach_pii_stats(
        {
            "codigo_prinex": exact,
            "aplica": contrato is not None,
            "contrato": contrato,
            "source": source,
            "message": None if contrato else "Sin contrato de alquiler / ex-tenant para el activo.",
        },
        contrato_stats,
    )
