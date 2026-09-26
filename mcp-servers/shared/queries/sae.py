"""Consultas SAE (alssae-SAE_ALISEDA) — expedientes judiciales."""
from __future__ import annotations

from typing import Any

from shared.config import db_name
from shared.db import (
    DatabaseError,
    column_exists,
    database_accessible,
    database_exists,
    fetch_all,
    fetch_one,
    table_exists,
)
from shared.pii import attach_pii_stats, mask_records_with_stats
from shared.prinex import prinex_match_like_values, sql_like_patterns
from shared.sql_ids import require_identifier

_EXPORT_VIEW = "vw_ExportacionExpedientes"
_BIENES_TABLE = "dtExpedientesBienes"


def _ensure_sae(database: str) -> None:
    if not database_exists(database):
        raise DatabaseError(f"Base [{database}] no disponible en SQL Server.")
    if not database_accessible(database):
        raise DatabaseError(
            f"Base [{database}] no accesible (restauración en curso o sin permisos para sa)."
        )


def _find_expedientes_table(database: str) -> str | None:
    for name in (_BIENES_TABLE, "ExpedientesBienes", "EXPEDIENTES_BIENES"):
        if table_exists(database, "dbo", name):
            return name
    rows = fetch_all(
        database,
        """
        SELECT TOP 5 TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_SCHEMA = 'dbo' AND TABLE_NAME LIKE '%Expediente%'
        ORDER BY TABLE_NAME
        """,
    )
    return rows[0]["TABLE_NAME"] if rows else None


def _view_exists(database: str, view: str) -> bool:
    row = fetch_one(
        database,
        "SELECT 1 AS ok FROM sys.views WHERE name = ?",
        (view,),
    )
    return bool(row)


def _prinex_columns(database: str, table: str) -> list[str]:
    cols: list[str] = []
    for col in (
        "IDPrinex",
        "RefUnicaPrinex",
        "CodigoPrinex",
        "CodigoActivo",
        "Codigo",
        "IdPrinex",
        "ReferenciaPrinex",
    ):
        if column_exists(database, "dbo", table, col):
            cols.append(col)
    return cols


def _clean(val: Any) -> str | None:
    if val is None:
        return None
    text = str(val).strip()
    return text if text else None


def _juzgado_label(row: dict[str, Any]) -> str | None:
    parts = [
        _clean(row.get("DesJuzgado")),
        _clean(row.get("NumeroJuzgado")),
        _clean(row.get("DesPoblacionJuzgado")),
        _clean(row.get("DesProvinciaJuzgado")),
    ]
    label = " · ".join(p for p in parts if p)
    if label:
        return label
    fallback = " · ".join(
        p
        for p in (_clean(row.get("CJ_Juzgado1")), _clean(row.get("NumJuzgado")))
        if p
    )
    return fallback or None


def _summarize_expediente(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in (
        "IDExpediente",
        "IDExpedienteBien",
        "IDPrinex",
        "Descripcion",
        "FechaAlta",
        "Observaciones",
        "Direccion",
        "CP",
        "RefCatastral",
        "FechaUltimaFase",
    ):
        if key in row and row[key] not in (None, ""):
            out[key] = row[key]

    tipo = _clean(row.get("Procedimiento") or row.get("TipoProcedimientoDesc"))
    if tipo:
        out["tipo_procedimiento"] = tipo

    fase = _clean(row.get("DesFase") or row.get("UltimaFase"))
    if fase:
        out["fase"] = fase

    juzgado = _juzgado_label(row)
    if juzgado:
        out["juzgado"] = juzgado

    procurador = _clean(row.get("DesProcurador") or row.get("ReferenciaProcurador"))
    if procurador:
        out["procurador"] = procurador

    gestor = _clean(row.get("DescGestor"))
    if gestor:
        out["gestor_judicial"] = gestor

    numero = _clean(row.get("NumProcedimiento") or row.get("NumeroAuto1"))
    if numero:
        out["numero_procedimiento"] = numero

    return out


def _build_prinex_where(
    prinex_cols: list[str],
    like_values: tuple[str, ...],
) -> tuple[str, list[Any]]:
    conditions: list[str] = []
    params: list[Any] = []
    for col in prinex_cols:
        col_conds: list[str] = []
        for val in like_values:
            if "%" in val:
                col_conds.append(f"CAST(eb.[{col}] AS NVARCHAR(200)) LIKE ?")
            else:
                col_conds.append(f"CAST(eb.[{col}] AS NVARCHAR(200)) = ?")
            params.append(val)
        conditions.append("(" + " OR ".join(col_conds) + ")")
    return " OR ".join(conditions), params


def _judicial_query_parts(database: str) -> tuple[str, str]:
    """SELECT y FROM con JOIN a cabecera judicial (vista export o tablas base)."""
    if _view_exists(database, _EXPORT_VIEW):
        select_sql = """
            eb.IDExpedienteBien,
            eb.IDExpediente,
            eb.IDPrinex,
            eb.Descripcion,
            eb.Direccion,
            eb.CP,
            eb.FechaAlta,
            eb.Observaciones,
            eb.RefCatastral,
            ve.Procedimiento,
            ve.DesFase,
            ve.UltimaFase,
            ve.FechaUltimaFase,
            ve.DesJuzgado,
            ve.NumeroJuzgado,
            ve.DesPoblacionJuzgado,
            ve.DesProvinciaJuzgado,
            ve.DesProcurador,
            ve.ReferenciaProcurador,
            ve.NumProcedimiento,
            e.DescGestor,
            e.NumeroAuto1,
            e.CJ_Juzgado1,
            e.NumJuzgado
        """
        from_sql = f"""
            FROM dbo.dtExpedientesBienes eb
            LEFT JOIN dbo.dtExpedientes e ON e.IDExpediente = eb.IDExpediente
            LEFT JOIN dbo.{_EXPORT_VIEW} ve ON ve.IDExpediente = eb.IDExpediente
        """
        return select_sql, from_sql

    select_sql = """
        eb.IDExpedienteBien,
        eb.IDExpediente,
        eb.IDPrinex,
        eb.Descripcion,
        eb.Direccion,
        eb.CP,
        eb.FechaAlta,
        eb.Observaciones,
        eb.RefCatastral,
        tp.Descripcion AS Procedimiento,
        fase.DesFase,
        fase.FechaAlta AS FechaUltimaFase,
        j.Nombre AS DesJuzgado,
        e.NumJuzgado AS NumeroJuzgado,
        e.ReferenciaProcurador AS DesProcurador,
        e.ReferenciaProcurador,
        e.NumProcedimiento,
        e.DescGestor,
        e.NumeroAuto1,
        e.CJ_Juzgado1,
        e.NumJuzgado
    """
    from_sql = """
        FROM dbo.dtExpedientesBienes eb
        LEFT JOIN dbo.dtExpedientes e ON e.IDExpediente = eb.IDExpediente
        LEFT JOIN dbo.msTiposProcedimiento tp ON tp.IDTipoProcedimiento = e.IDTipoProcedimiento1
        LEFT JOIN dbo.dtJuzgados j ON j.IDJuzgado = e.IDJuzgado
        OUTER APPLY (
            SELECT TOP 1
                mfei.Descripcion AS DesFase,
                fpe.FechaAlta
            FROM dbo.dtFasesPorExpediente fpe
            LEFT JOIN dbo.msFasesExpedientePorIdioma mfei
                ON mfei.IDFaseExpediente = fpe.IDFaseExpediente
            WHERE fpe.IDExpediente = eb.IDExpediente
            ORDER BY fpe.FechaAlta DESC
        ) fase
    """
    return select_sql, from_sql


def _fetch_expedientes(
    database: str,
    *,
    limit: int,
    codigo_prinex: str,
) -> tuple[list[dict[str, Any]], int, str]:
    table = _find_expedientes_table(database)
    if not table:
        raise DatabaseError(f"No se encontró tabla de expedientes en [{database}].")

    prinex_cols = _prinex_columns(database, table)
    if not prinex_cols:
        raise DatabaseError(f"Tabla [{table}] sin columnas Prinex reconocibles.")

    exact, like_values = prinex_match_like_values(codigo_prinex)
    where, params = _build_prinex_where(prinex_cols, like_values)

    count_row = fetch_one(
        database,
        f"SELECT COUNT(*) AS cnt FROM dbo.[{table}] eb WHERE {where}",
        tuple(params),
    )
    count = int(count_row["cnt"]) if count_row and count_row.get("cnt") is not None else 0

    select_sql, from_sql = _judicial_query_parts(database)
    order_params = (exact, f"%{exact}%")
    rows = fetch_all(
        database,
        f"""
        SELECT TOP {int(limit)}
            {select_sql}
        {from_sql}
        WHERE {where}
        ORDER BY
            CASE
                WHEN CAST(eb.IDPrinex AS NVARCHAR(200)) = ? THEN 0
                WHEN CAST(eb.IDPrinex AS NVARCHAR(200)) LIKE ? THEN 1
                ELSE 2
            END,
            eb.FechaAlta DESC
        """,
        tuple(params) + order_params,
    )
    return rows, count, exact


def list_expedientes_sae(codigo_prinex: str) -> dict[str, Any]:
    database = db_name("DB_SAE", "alssae-SAE_ALISEDA")
    exact = sql_like_patterns(codigo_prinex)[0]
    if not database_exists(database):
        return {
            "source": database,
            "codigo_prinex": exact,
            "expedientes": [],
            "count": 0,
            "message": f"Base [{database}] no disponible.",
        }
    if not database_accessible(database):
        return {
            "source": database,
            "codigo_prinex": exact,
            "expedientes": [],
            "count": 0,
            "message": f"Base [{database}] no accesible (restauración o permisos).",
        }
    _ensure_sae(database)

    rows, count, exact = _fetch_expedientes(database, limit=25, codigo_prinex=codigo_prinex)
    summaries = [_summarize_expediente(r) for r in rows[:5]]
    muestra, pii_stats = mask_records_with_stats(summaries)

    return attach_pii_stats(
        {
            "source": database,
            "codigo_prinex": exact,
            "table": _BIENES_TABLE,
            "count": count,
            "tiene_expedientes": count > 0,
            "expedientes_muestra": muestra,
            "message": None if count else "Sin expedientes judiciales para el activo.",
        },
        pii_stats,
    )


def get_expediente_sae(codigo_prinex: str, expediente_id: str) -> dict[str, Any]:
    require_identifier(expediente_id)
    database = db_name("DB_SAE", "alssae-SAE_ALISEDA")
    _ensure_sae(database)

    rows, _, exact = _fetch_expedientes(database, limit=25, codigo_prinex=codigo_prinex)
    summaries = [_summarize_expediente(r) for r in rows]
    masked, pii_stats = mask_records_with_stats(summaries)

    needle = expediente_id.strip().lower()
    for summary, masked_row in zip(summaries, masked, strict=False):
        haystack = " ".join(str(v) for v in summary.values() if v is not None).lower()
        if needle in haystack:
            return attach_pii_stats({"codigo_prinex": exact, "expediente": masked_row}, pii_stats)
        if needle == str(summary.get("IDExpediente", "")).lower():
            return attach_pii_stats({"codigo_prinex": exact, "expediente": masked_row}, pii_stats)
        if needle == str(summary.get("IDExpedienteBien", "")).lower():
            return attach_pii_stats({"codigo_prinex": exact, "expediente": masked_row}, pii_stats)

    if masked and expediente_id.isdigit():
        idx = int(expediente_id) - 1
        if 0 <= idx < len(masked):
            return attach_pii_stats({"codigo_prinex": exact, "expediente": masked[idx]}, pii_stats)

    return attach_pii_stats(
        {
            "codigo_prinex": exact,
            "expediente": None,
            "message": "Expediente no encontrado.",
        },
        {},
    )
