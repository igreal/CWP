"""Consultas NewMMT (ALS_NEWMMT) — ficha del activo."""
from __future__ import annotations

from typing import Any

from shared.config import db_name
from shared.db import DatabaseError, database_exists, fetch_all, fetch_one, find_prinex_match_columns
from shared.pii import attach_pii_stats, mask_record, mask_record_with_stats, mask_records_with_stats
from shared.prinex import match_order_sql, normalize_codigo, sql_like_patterns, where_params


def search_activos(codigo_fragment: str, limit: int = 20) -> dict[str, Any]:
    """Busca activos por fragmento de ID Prinex (p. ej. 796 o 796-404)."""
    database = db_name("DB_NEWMMT", "ALS_NEWMMT")
    if not database_exists(database):
        raise DatabaseError(f"Base [{database}] no disponible en SQL Server local.")

    frag = (codigo_fragment or "").strip().replace(" ", "")
    if not frag:
        return {"source": database, "fragment": "", "activos": [], "message": "Indica un fragmento de código."}

    like = f"%{frag}%"
    limit = min(max(limit, 1), 50)

    if _table_exists(database, "dbo", "RealEstates"):
        rows = fetch_all(
            database,
            f"""
            SELECT TOP ({limit})
                Code AS Codigo,
                Address AS Direccion,
                PostalCode AS CP,
                Province AS Provincia,
                CadastralReference AS ReferenciaCatastral
            FROM dbo.RealEstates
            WHERE IsDeleted = 0
              AND CAST(Code AS NVARCHAR(200)) LIKE ?
            ORDER BY Code
            """,
            (like,),
        )
        activos, stats = mask_records_with_stats(rows)
        if activos:
            return attach_pii_stats(
                {
                    "source": database,
                    "fragment": frag,
                    "activos": activos,
                    "total": len(activos),
                    "search_mode": "RealEstates",
                    "message": None,
                },
                stats,
            )

    if _table_exists(database, "dbo", "FACTIVOS"):
        rows = fetch_all(
            database,
            """
            SELECT TOP (?) Codigo, Tipologia, Direccion, Poblacion, CP
            FROM dbo.FACTIVOS
            WHERE CAST(Codigo AS NVARCHAR(100)) LIKE ?
            ORDER BY Codigo
            """,
            (limit, like),
        )
        activos, stats = mask_records_with_stats(rows)
        return attach_pii_stats(
            {
                "source": database,
                "fragment": frag,
                "activos": activos,
                "total": len(activos),
                "message": None if activos else f"No hay activos que coincidan con «{frag}».",
            },
            stats,
        )

    activos, stats = _search_activos_integration(database, frag, limit)
    return attach_pii_stats(
        {
            "source": database,
            "fragment": frag,
            "activos": activos,
            "total": len(activos),
            "search_mode": "integration_tables",
            "message": None if activos else f"No hay activos que coincidan con «{frag}».",
        },
        stats,
    )


def _search_activos_integration(
    database: str, frag: str, limit: int
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Fallback cuando FACTIVOS no existe: tablas de integración con columna Prinex."""
    like = f"%{frag}%"
    seen: set[str] = set()
    activos: list[dict[str, Any]] = []
    stats: dict[str, int] = {}

    candidates = find_prinex_match_columns(database)
    prinex_cols = [(t, c) for t, c in candidates if "prinex" in c.lower()]
    whitelist = [(t, c) for t, c in prinex_cols if "ETLRealEstatesWhiteList" in t]
    others = [(t, c) for t, c in prinex_cols if (t, c) not in whitelist]
    search_order = whitelist + others
    if not search_order:
        search_order = candidates[:5]

    for table, column in search_order:
        if len(activos) >= limit:
            break
        schema, table_name = table.split(".", 1)
        remaining = limit - len(activos)
        try:
            rows = fetch_all(
                database,
                f"""
                SELECT TOP (?) CAST([{column}] AS NVARCHAR(200)) AS Codigo
                FROM [{schema}].[{table_name}]
                WHERE CAST([{column}] AS NVARCHAR(200)) LIKE ?
                  AND CAST([{column}] AS NVARCHAR(200)) <> ''
                ORDER BY [{column}]
                """,
                (remaining, like),
            )
        except DatabaseError:
            continue
        for row in rows:
            code = (row.get("Codigo") or "").strip()
            if not code or code in seen:
                continue
            seen.add(code)
            activos.append(mask_record({"Codigo": code, "source_table": table}, stats))
    return activos, stats


_REAL_ESTATES_SELECT = """
            SELECT TOP 1
                Code AS ID_PRINEX,
                Address AS DIRECCION,
                AcronymAddress AS SIGLAS_VIA,
                NameAddress AS NOMBRE_VIA,
                NumberAddress AS NUMERO,
                PostalCode AS CODIGO_POSTAL,
                Province AS PROVINCIA,
                CadastralReference AS REFERENCIA_CATASTRAL,
                RegisteredProperty AS FINCA_REGISTRAL,
                PropertyRegister AS REGISTRO_PROPIEDAD,
                PropertyRegistrationNumber AS NUM_INSCRIPCION,
                PropertyRegistrationLocation AS LOCALIDAD_REGISTRO,
                LegalStatus AS ESTADO_LEGAL,
                CommercialTechnicalState AS ESTADO_TECNICO_COMERCIAL,
                CommercialState AS ESTADO_COMERCIAL,
                StateSale AS ESTADO_VENTA,
                Price AS PRECIO,
                MinimalPrice AS PRECIO_MINIMO,
                PurchaseDate AS FECHA_COMPRA,
                SaleDate AS FECHA_VENTA,
                Volume AS SUPERFICIE,
                Business AS CARTERA_NEGOCIO,
                SubPortfolioOrigin AS CARTERA_ORIGEN,
                SpecialCondition AS VENTA_ESPECIAL,
                GeneralState AS ESTADO_GENERAL,
                Observations AS OBSERVACIONES,
                Servicer AS SERVICER,
                Collateral AS COLATERAL,
                LoanState AS ESTADO_PRESTAMO,
                UniqueCodeRealEstate AS CODIGO_UNICO
            FROM dbo.RealEstates
            WHERE IsDeleted = 0
"""


def get_asset_general(codigo_prinex: str) -> dict[str, Any]:
    """Ficha estructurada del activo desde NewMMT (RealEstates)."""
    database = db_name("DB_NEWMMT", "ALS_NEWMMT")
    if not database_exists(database):
        raise DatabaseError(f"Base [{database}] no disponible en SQL Server local.")

    exact, like_full, like_suffix = sql_like_patterns(codigo_prinex)
    params = where_params(exact, like_full, like_suffix)
    if _table_exists(database, "dbo", "RealEstates"):
        row = fetch_one(
            database,
            f"{_REAL_ESTATES_SELECT} AND CAST(Code AS NVARCHAR(200)) = ?",
            (exact,),
        )
        if not row:
            row = fetch_one(
                database,
                f"""
                {_REAL_ESTATES_SELECT}
                  AND (
                    CAST(Code AS NVARCHAR(200)) = ?
                    OR CAST(Code AS NVARCHAR(200)) LIKE ?
                    OR CAST(Code AS NVARCHAR(200)) LIKE ?
                  )
                {match_order_sql("Code")}
                """,
                params,
            )
        if row:
            matched = normalize_codigo(str(row.get("ID_PRINEX") or ""))
            if matched == exact:
                ficha, stats = mask_record_with_stats(row)
                return attach_pii_stats(
                    {
                        "source": database,
                        "source_table": "dbo.RealEstates",
                        "codigo_prinex": exact,
                        "ficha": ficha,
                        "match_quality": "exact",
                    },
                    stats,
                )

    from shared.queries import gdp as gdp_queries

    gdp_general = gdp_queries.get_inmueble_general(codigo_prinex)
    if gdp_general.get("ficha"):
        return gdp_general

    return get_ficha_activo_legacy(codigo_prinex)


def get_ficha_activo_legacy(codigo_prinex: str) -> dict[str, Any]:
    database = db_name("DB_NEWMMT", "ALS_NEWMMT")
    exact, like_full, like_suffix = sql_like_patterns(codigo_prinex)

    if _table_exists(database, "dbo", "FACTIVOS"):
        row = fetch_one(
            database,
            """
            SELECT TOP 1 *
            FROM dbo.FACTIVOS
            WHERE CAST(Codigo AS NVARCHAR(100)) = ?
               OR CAST(Codigo AS NVARCHAR(100)) LIKE ?
               OR CAST(Codigo AS NVARCHAR(100)) LIKE ?
            """,
            (exact, like_full, like_suffix),
        )
        if row:
            ficha, stats = mask_record_with_stats(row)
            return attach_pii_stats(
                {"source": database, "codigo_prinex": exact, "ficha": ficha},
                stats,
            )

    # Fallback: descubrir columna Prinex
    for table, column in find_prinex_match_columns(database):
        schema, table_name = table.split(".", 1)
        row = fetch_one(
            database,
            f"""
            SELECT TOP 1 *
            FROM [{schema}].[{table_name}]
            WHERE CAST([{column}] AS NVARCHAR(200)) = ?
               OR CAST([{column}] AS NVARCHAR(200)) LIKE ?
               OR CAST([{column}] AS NVARCHAR(200)) LIKE ?
            """,
            (exact, like_full, like_suffix),
        )
        if row:
            ficha, stats = mask_record_with_stats(row)
            return attach_pii_stats(
                {
                    "source": database,
                    "codigo_prinex": exact,
                    "matched_table": table,
                    "matched_column": column,
                    "ficha": ficha,
                },
                stats,
            )

    return attach_pii_stats(
        {"source": database, "codigo_prinex": exact, "ficha": None, "message": "Activo no encontrado en NewMMT."},
        {},
    )


def get_ficha_activo(codigo_prinex: str) -> dict[str, Any]:
    """Retrocompat: alias de get_asset_general."""
    return get_asset_general(codigo_prinex)


def _table_exists(database: str, schema: str, table: str) -> bool:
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
