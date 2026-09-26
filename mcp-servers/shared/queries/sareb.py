"""Consultas DE-VAYS: bucket VAyS y ficha qprnx sobre ALSPM_OTHERS."""
from __future__ import annotations

import base64
import hashlib
import io
from datetime import date, datetime, timedelta
from typing import Any

from openpyxl import Workbook

from shared.config import db_name
from shared.db import DatabaseError, database_accessible, fetch_all, fetch_one, table_exists
from shared.excel_utils import XLSX_MIME
from shared.fs_sandbox import safe_filename
from shared.pii import attach_pii_stats, mask_records_with_stats
from shared.sql_ids import IdListError, in_placeholders, sql_ident, validate_ids

STALE_AFTER = timedelta(hours=36)

_BALANCE = "REP_REO_BALANCE_DAY"
_ALQUILERES = "REP_REO_ALQUILERES_DAY"
_TSCD = "TSCD_CODIGOS_PROPIOS"

MUESTRA_BUCKET_LIMITE_DEFAULT = 5
MUESTRA_BUCKET_LIMITE_MAX = 25

ANEXO1_SERVICER = "SMO Anticipa-Aliseda"
ANEXO1_ESTRATEGIAS = ("A12", "A14", "B14")
ANEXO1_HEADERS = ("ID_ACTIVO_SAREB", "DES_SERVICER_COMERCIAL", "ESTRATEGIA")
ANEXO1_A1_PRUEBA = (
    "Particularidades · FICHERO DE PRUEBA GENERADO POR KIRIL — NO USAR EN PRODUCCION"
)


def _now() -> datetime:
    return datetime.now()


def _db(key: str, default: str) -> str:
    name = db_name(key, default)
    try:
        sql_ident(name)
    except IdListError as exc:
        raise DatabaseError(str(exc)) from exc
    if not database_accessible(name):
        raise DatabaseError(f"Base [{name}] no accesible en SQL Server.")
    return name


def _require_table(database: str, schema: str, table: str) -> None:
    if not table_exists(database, schema, table):
        raise DatabaseError(f"No existe {database}.{schema}.{table}.")


def _max_dt_carga_sql(db: str, table: str) -> str:
    return f"(SELECT MAX([DT_CARGA]) FROM {db}.[dbo].[{table}])"


def _latest_fotos(database: str, db: str) -> dict[str, Any]:
    row = fetch_one(
        database,
        f"""
        SELECT
            {_max_dt_carga_sql(db, _BALANCE)} AS balance,
            {_max_dt_carga_sql(db, _ALQUILERES)} AS alquileres,
            {_max_dt_carga_sql(db, _TSCD)} AS tscd
        """,
    )
    return dict(row or {})


def _serialize_dt(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _as_naive_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None) if value.tzinfo else value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    return None


def _foto_warning(fotos: dict[str, Any], now: datetime | None = None) -> str | None:
    """Aviso si una foto supera 36 h o no hay carga. No exige 'hoy'."""
    stamp = now or _now()
    stale: list[str] = []
    for name, value in fotos.items():
        if value is None:
            stale.append(f"{name} (sin carga)")
            continue
        dt = _as_naive_datetime(value)
        if dt is None:
            continue
        if stamp - dt > STALE_AFTER:
            stale.append(name)
    if not stale:
        return None
    hours = int(STALE_AFTER.total_seconds() // 3600)
    return (
        f"Foto(s) con más de {hours} h o vacía: {', '.join(stale)}. "
        "Usar la última carga disponible; no exigir fecha de hoy."
    )


def _limite_muestra(limite: Any) -> int:
    """Tope duro de la ventana. No consulta; recorta el argumento."""
    if limite is None:
        n = MUESTRA_BUCKET_LIMITE_DEFAULT
    else:
        try:
            n = int(limite)
        except (TypeError, ValueError):
            n = MUESTRA_BUCKET_LIMITE_DEFAULT
    if n < 1:
        n = MUESTRA_BUCKET_LIMITE_DEFAULT
    return min(n, MUESTRA_BUCKET_LIMITE_MAX)


def _optional_bool(value: Any) -> bool | None:
    """Vacío = sin filtrar. true/false (y equivalentes habituales) = filtro."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1) and type(value) is not bool:
        return bool(value)
    text = str(value).strip().lower()
    if text in ("", "none", "null"):
        return None
    if text in ("true", "1", "verdadero", "si", "sí"):
        return True
    if text in ("false", "0", "falso", "no"):
        return False
    return None


def _orden_sql(orden: Any) -> str:
    """Solo 'aleatorio' o 'id'. Nunca se interpola el texto del usuario."""
    token = str(orden or "aleatorio").strip().lower()
    if token == "id":
        return "BALANCE.[ID_SAREB]"
    return "NEWID()"


def _filtros_balance(
    bucket: Any = "",
    con_prinex: Any = None,
    reservado: Any = None,
) -> tuple[str, list[Any]]:
    """WHERE extra sobre el resultado del bucket. Parametrizado; no toca los JOIN."""
    clauses: list[str] = []
    params: list[Any] = []
    bucket_txt = "" if bucket is None else str(bucket).strip()
    if bucket_txt:
        clauses.append("BALANCE.[DES_BUCKET_BALANCE] = ?")
        params.append(bucket_txt)
    flag_prinex = _optional_bool(con_prinex)
    if flag_prinex is True:
        clauses.append("VAYS.[PK_ID_ACTIVO_PRINEX] IS NOT NULL")
    elif flag_prinex is False:
        clauses.append("VAYS.[PK_ID_ACTIVO_PRINEX] IS NULL")
    flag_res = _optional_bool(reservado)
    if flag_res is True:
        # Misma regla que el CASE RESERVADO: solo '0' es Falso; NULL cuenta Verdadero.
        clauses.append("(BALANCE.[IND_RESERVADO] IS NULL OR BALANCE.[IND_RESERVADO] <> '0')")
    elif flag_res is False:
        clauses.append("BALANCE.[IND_RESERVADO] = '0'")
    return "\n          AND ".join(clauses), params


_VAYS_COLS_FULL = """[DT_VIGENCIA_FIN],
                [PK_ID_ACTIVO_PRINEX],
                [CD_INMUEBLE_COMPLETO],
                [PK_PRINEX_FUENTE],
                CASE
                    WHEN [CD_VAYS] = 1 THEN 'DEFINITIVO'
                    WHEN [CD_VAYS] = 2 THEN 'ANALISIS 30 DIAS'
                    WHEN [CD_VAYS] = 3 THEN 'ANALISIS VAYS NEGATIVO'
                    WHEN [CD_VAYS] = 4 THEN 'INDICIOS NO VULNERABLE'
                    ELSE 'Sin Definir'
                END AS DS_VAYS"""
_VAYS_COLS_IDS = "[PK_ID_ACTIVO_PRINEX], [CD_INMUEBLE_COMPLETO]"


def _from_balance(db: str) -> str:
    return f"FROM {db}.[dbo].[{_BALANCE}] BALANCE"


def _vays_join_sql(db: str, select_cols: str) -> str:
    """LEFT JOIN TSCD (misma regla de foto/fuente). select_cols no se interpola de input."""
    max_tscd = _max_dt_carga_sql(db, _TSCD)
    return f"""LEFT JOIN (
            SELECT
                {select_cols}
            FROM {db}.[dbo].[{_TSCD}]
            WHERE DT_VIGENCIA_FIN = '9999-12-31'
              AND PK_PRINEX_FUENTE = 'ANTICIPA'
              AND SUBSTRING([CD_INMUEBLE_COMPLETO], 8, 3) = '042'
              AND [DT_CARGA] = {max_tscd}
        ) VAYS ON VAYS.[CD_INMUEBLE_COMPLETO] = BALANCE.COD_INMUEBLE_COMPLETO"""


def _join_vays(db: str) -> str:
    """BALANCE + TSCD. Sin ALQUILERES: sirve para IDs, resumen y filtros PRINEX."""
    return f"""{_from_balance(db)}
        {_vays_join_sql(db, _VAYS_COLS_FULL)}"""


def _join_alquileres(db: str) -> str:
    """LEFT JOIN de contratos. Solo en el SELECT canónico de filas."""
    max_alquileres = _max_dt_carga_sql(db, _ALQUILERES)
    return f"""LEFT JOIN (
            SELECT
                [CD_FECHA_FOTO],
                ALQUILERES.[CD_INMUEBLE_COMPLETO],
                [ID_SAREB],
                ALQUILERES.[CD_CONTRATO],
                CASE
                    WHEN [DEUDA_TOTAL] <> 0 THEN 'Si'
                    ELSE 'No'
                END AS Deuda_contrato,
                N_Activos_contrato
            FROM {db}.[dbo].[{_ALQUILERES}] ALQUILERES
            LEFT JOIN (
                SELECT
                    [CD_CONTRATO],
                    COUNT([ID_SAREB]) AS N_Activos_contrato
                FROM {db}.[dbo].[{_ALQUILERES}]
                WHERE DES_BUCKET_BALANCE = 'ALQUILADOS'
                  AND [DT_CARGA] = {max_alquileres}
                GROUP BY [CD_CONTRATO]
            ) activos_contrato ON activos_contrato.CD_CONTRATO = ALQUILERES.[CD_CONTRATO]
            WHERE DES_BUCKET_BALANCE = 'ALQUILADOS'
              AND ALQUILERES.[DT_CARGA] = {max_alquileres}
        ) ALQUILER ON ALQUILER.CD_INMUEBLE_COMPLETO = BALANCE.COD_INMUEBLE_COMPLETO"""


def _join_bucket_vays(db: str) -> str:
    """FROM + JOINs canónicos del detalle. No se tocan las columnas ni el JOIN de alquileres."""
    return f"""{_join_vays(db)}
        {_join_alquileres(db)}"""


def _sql_bucket_vays(
    db: str,
    *,
    top: int | None = None,
    where_extra: str = "",
    order_by: str = "",
) -> str:
    """SELECT canónico del bucket. Solo cambian TOP, WHERE extra y ORDER BY.

    - query_bucket_vays: ``BALANCE.[ID_SAREB] IN (...)`` (sin TOP ni ORDER)
    - muestra_bucket_vays (fase 2): igual que query_bucket_vays para los IDs
      elegidos en fase 1. Los JOIN y las columnas no se tocan.
    """
    max_balance = _max_dt_carga_sql(db, _BALANCE)
    select_prefix = f"TOP ({top})\n            " if top else ""
    extra = f"{where_extra}\n          AND " if (where_extra or "").strip() else ""
    where = f"{extra}BALANCE.[DT_CARGA] = {max_balance}"
    order = f"\n        ORDER BY {order_by}" if order_by else ""
    return f"""
        SELECT
            {select_prefix}BALANCE.[ID_SAREB],
            VAYS.[PK_ID_ACTIVO_PRINEX] AS ID_PRINEX,
            BALANCE.[COD_INMUEBLE_COMPLETO],
            BALANCE.[DES_BUCKET_BALANCE],
            BALANCE.[DES_SUBBUCKET_BALANCE],
            CASE
                WHEN ALQUILER.[CD_CONTRATO] IS NULL THEN 'Sin contrato'
                ELSE ALQUILER.[CD_CONTRATO]
            END AS COD_CONTRATO,
            CASE
                WHEN ALQUILER.N_Activos_contrato IS NULL THEN 0
                ELSE ALQUILER.N_Activos_contrato
            END AS Activos_contrato,
            '' AS activos_asociados_pendiente_incluir,
            CASE
                WHEN BALANCE.[IND_RESERVADO] = '0' THEN 'Falso'
                ELSE 'Verdadero'
            END AS RESERVADO,
            VAYS.DS_VAYS,
            ALQUILER.Deuda_contrato,
            BALANCE.[CD_PROMOCION_PRNX]
        {_join_bucket_vays(db)}
        WHERE {where}{order}
    """


def _n_foto_balance(database: str, db: str) -> int:
    max_balance = _max_dt_carga_sql(db, _BALANCE)
    row = fetch_one(
        database,
        f"SELECT COUNT(*) AS n FROM {db}.[dbo].[{_BALANCE}] WHERE [DT_CARGA] = {max_balance}",
    )
    return int((row or {}).get("n") or 0)


def _prepare_bucket() -> tuple[str, str, dict[str, Any]]:
    database = _db("DB_ALSPM_OTHERS", "ALSPM_OTHERS")
    _require_table(database, "dbo", _BALANCE)
    _require_table(database, "dbo", _ALQUILERES)
    _require_table(database, "dbo", _TSCD)
    db = sql_ident(database)
    return database, db, _latest_fotos(database, db)


def query_bucket_vays(ids_sareb: Any) -> dict[str, Any]:
    """Query fija del bucket VAyS. Sólo cambia la lista de IDs SAREB (columna A)."""
    try:
        ids = validate_ids(ids_sareb, "sareb")
    except IdListError as exc:
        return {"ok": False, "error": str(exc), "filas": [], "total": 0}

    database, db, fotos = _prepare_bucket()
    warning = _foto_warning(fotos)
    sql = _sql_bucket_vays(
        db,
        where_extra=f"BALANCE.[ID_SAREB] IN ({in_placeholders(len(ids))})",
    )
    rows, pii_stats = mask_records_with_stats(fetch_all(database, sql, tuple(ids)))
    encontrados = {str(row.get("ID_SAREB") or "").strip() for row in rows}
    sin_resultado = [value for value in ids if value not in encontrados]
    missing_msg = None if not sin_resultado else (
        f"{len(sin_resultado)} ID(s) SAREB sin fila en el bucket. No inventar ID PRINEX: escalar."
    )
    message = " ".join(part for part in (warning, missing_msg) if part) or None
    return attach_pii_stats(
        {
            "source": f"{database}.dbo",
            "ids_pedidos": len(ids),
            "filas": rows,
            "total": len(rows),
            "sin_resultado": sin_resultado,
            "fotos": {name: _serialize_dt(value) for name, value in fotos.items()},
            "warning": warning,
            "message": message,
        },
        pii_stats,
    )


def _sql_ids_muestra(
    db: str,
    *,
    top: int,
    where_extra: str = "",
    order_by: str = "NEWID()",
    need_vays: bool = False,
) -> str:
    """Fase 1: solo ID_SAREB. Sin ALQUILERES. VAYS solo si el filtro PRINEX lo pide."""
    max_balance = _max_dt_carga_sql(db, _BALANCE)
    extra = f"{where_extra}\n          AND " if (where_extra or "").strip() else ""
    join = (
        f"{_from_balance(db)}\n        {_vays_join_sql(db, _VAYS_COLS_IDS)}"
        if need_vays
        else _from_balance(db)
    )
    return f"""
        SELECT TOP ({top})
            BALANCE.[ID_SAREB]
        {join}
        WHERE {extra}BALANCE.[DT_CARGA] = {max_balance}
        ORDER BY {order_by}
    """


def _ids_from_rows(rows: list[dict[str, Any]]) -> list[str]:
    ids: list[str] = []
    seen: set[str] = set()
    for row in rows:
        value = str(row.get("ID_SAREB") or "").strip()
        if not value or value in seen:
            continue
        seen.add(value)
        ids.append(value)
    return ids


def _ordenar_filas_por_ids(
    rows: list[dict[str, Any]], ids: list[str]
) -> list[dict[str, Any]]:
    by_id = {str(row.get("ID_SAREB") or "").strip(): row for row in rows}
    return [by_id[item] for item in ids if item in by_id]


def muestra_bucket_vays(
    limite: int = MUESTRA_BUCKET_LIMITE_DEFAULT,
    bucket: str = "",
    con_prinex: Any = None,
    reservado: Any = None,
    orden: str = "aleatorio",
) -> dict[str, Any]:
    """Ventana de la foto viva. El detalle es el de query_bucket_vays.

    Fase 1: elige IDs sobre BALANCE (+ VAYS si con_prinex). Fase 2: JOIN
    canónico solo para esos IDs. Filtros solo en el WHERE. Vacío = sin filtrar.
    orden=aleatorio → ORDER BY NEWID(); orden=id → ORDER BY ID_SAREB (reproducible).
    """
    limite_aplicado = _limite_muestra(limite)
    where_extra, params = _filtros_balance(bucket, con_prinex, reservado)
    database, db, fotos = _prepare_bucket()
    n_disponibles = _n_foto_balance(database, db)
    id_sql = _sql_ids_muestra(
        db,
        top=limite_aplicado,
        where_extra=where_extra,
        order_by=_orden_sql(orden),
        need_vays=_optional_bool(con_prinex) is not None,
    )
    ids = _ids_from_rows(fetch_all(database, id_sql, tuple(params)))
    if not ids:
        return attach_pii_stats(
            {
                "ok": True,
                "source": f"{database}.dbo",
                "foto": _serialize_dt(fotos.get("balance")),
                "n_disponibles": n_disponibles,
                "limite_aplicado": limite_aplicado,
                "filas": [],
            },
            {},
        )
    sql = _sql_bucket_vays(
        db,
        where_extra=f"BALANCE.[ID_SAREB] IN ({in_placeholders(len(ids))})",
    )
    rows, pii_stats = mask_records_with_stats(fetch_all(database, sql, tuple(ids)))
    return attach_pii_stats(
        {
            "ok": True,
            "source": f"{database}.dbo",
            "foto": _serialize_dt(fotos.get("balance")),
            "n_disponibles": n_disponibles,
            "limite_aplicado": limite_aplicado,
            "filas": _ordenar_filas_por_ids(rows, ids),
        },
        pii_stats,
    )


def _sql_resumen_bucket_vays(db: str) -> str:
    """Agregados sobre BALANCE + VAYS. Cero IDs. Sin JOIN de alquileres."""
    return f"""
        SELECT
            BALANCE.[DES_BUCKET_BALANCE] AS bucket,
            VAYS.DS_VAYS AS ds_vays,
            COUNT(*) AS n,
            SUM(CASE WHEN VAYS.[PK_ID_ACTIVO_PRINEX] IS NOT NULL THEN 1 ELSE 0 END) AS con_prinex,
            SUM(CASE WHEN BALANCE.[IND_RESERVADO] = '0' THEN 0 ELSE 1 END) AS reservados
        {_join_vays(db)}
        WHERE BALANCE.[DT_CARGA] = {_max_dt_carga_sql(db, _BALANCE)}
        GROUP BY BALANCE.[DES_BUCKET_BALANCE], VAYS.DS_VAYS
    """


def _sql_con_contrato(db: str) -> str:
    """Recuento barato de la foto de alquileres. No se une a BALANCE."""
    return f"""
        SELECT COUNT(*) AS con_contrato
        FROM {db}.[dbo].[{_ALQUILERES}]
        WHERE DES_BUCKET_BALANCE = 'ALQUILADOS'
          AND [DT_CARGA] = {_max_dt_carga_sql(db, _ALQUILERES)}
    """


def _rollup_counts(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    tallied: dict[Any, int] = {}
    for row in rows:
        label = row.get(key)
        tallied[label] = tallied.get(label, 0) + int(row.get("n") or 0)
    return [
        {key: label, "n": n}
        for label, n in sorted(tallied.items(), key=lambda item: (-item[1], str(item[0] or "")))
    ]


def resumen_bucket_vays() -> dict[str, Any]:
    """Agregados de la foto viva. Sin IDs: sirve para elegir filtros de la muestra."""
    database, db, fotos = _prepare_bucket()
    rows = fetch_all(database, _sql_resumen_bucket_vays(db))
    contrato_row = fetch_one(database, _sql_con_contrato(db))
    total = 0
    con_prinex = 0
    reservados = 0
    for row in rows:
        n = int(row.get("n") or 0)
        total += n
        con_prinex += int(row.get("con_prinex") or 0)
        reservados += int(row.get("reservados") or 0)
    return {
        "ok": True,
        "foto": _serialize_dt(fotos.get("balance")),
        "total": total,
        "por_bucket": _rollup_counts(rows, "bucket"),
        "con_prinex": con_prinex,
        "sin_prinex": total - con_prinex,
        "por_ds_vays": _rollup_counts(rows, "ds_vays"),
        "reservados": reservados,
        "con_contrato": int((contrato_row or {}).get("con_contrato") or 0),
    }


def _parse_plazo(plazo: Any) -> date:
    if plazo in (None, ""):
        return _now().date()
    if isinstance(plazo, datetime):
        return plazo.date()
    if isinstance(plazo, date):
        return plazo
    text = str(plazo).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y%m%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"plazo no es una fecha válida: {plazo!r}")


def _id_entero(value: Any) -> int:
    return int(str(value).strip())


def _xlsx_anexo1_prueba(ids: list[int], plazo: date) -> bytes:
    """Anexo1 oficial en forma, marcado como prueba. Servicer y estrategia son inventados."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Anexo1"
    ws["A1"] = ANEXO1_A1_PRUEBA
    ws["A2"] = "Plazo:"
    ws["B2"] = plazo
    ws["B2"].number_format = "DD/MM/YYYY"
    for col, header in enumerate(ANEXO1_HEADERS, start=1):
        ws.cell(5, col, header)
    for i, id_sareb in enumerate(ids):
        row = 6 + i
        ws.cell(row, 1, id_sareb)
        ws.cell(row, 2, ANEXO1_SERVICER)
        ws.cell(row, 3, ANEXO1_ESTRATEGIAS[i % len(ANEXO1_ESTRATEGIAS)])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _xlsx_artifact(filename: str, content: bytes) -> dict[str, Any]:
    return {
        "filename": filename,
        "kind": "producto",
        "custodiar": True,
        "content_base64": base64.b64encode(content).decode("ascii"),
        "content_type": XLSX_MIME,
        "sha256": hashlib.sha256(content).hexdigest(),
        "size_bytes": len(content),
    }


def generar_anexo1_prueba(
    n: int = MUESTRA_BUCKET_LIMITE_DEFAULT,
    bucket: str = "",
    con_prinex: Any = None,
    reservado: Any = None,
    plazo: str = "",
) -> dict[str, Any]:
    """Anexo1 sintético de prueba. NO USAR EN PRODUCCIÓN: un perímetro real mueve activos.

    Mismos filtros que muestra_bucket_vays. Formato oficial (cabecera en fila 5).
    DES_SERVICER_COMERCIAL y ESTRATEGIA no existen en el bucket: se inventan para
    rellenar el formato (literal 'SMO Anticipa-Aliseda' y rotación A12/A14/B14).
    """
    try:
        plazo_dt = _parse_plazo(plazo)
    except ValueError as exc:
        return {"ok": False, "error": str(exc), "es_prueba": True, "ids": [], "n": 0}

    muestra = muestra_bucket_vays(
        limite=n,
        bucket=bucket,
        con_prinex=con_prinex,
        reservado=reservado,
    )
    if muestra.get("error"):
        return {**muestra, "ok": False, "es_prueba": True, "ids": [], "n": 0}

    ids: list[int] = []
    for row in muestra.get("filas") or []:
        raw = row.get("ID_SAREB")
        if raw is None or str(raw).strip() == "":
            continue
        try:
            ids.append(_id_entero(raw))
        except (TypeError, ValueError):
            continue

    if not ids:
        return {
            "ok": False,
            "error": (
                "Ningún activo cumple los filtros; cambia bucket/con_prinex/reservado "
                "o consulta resumen_bucket_vays."
            ),
            "es_prueba": True,
            "ids": [],
            "n": 0,
            "foto": muestra.get("foto"),
        }

    stamp = _now().strftime("%Y%m%d")
    nombre = safe_filename(f"PRUEBA_Anexo1_{stamp}_{len(ids)}activos.xlsx")
    content = _xlsx_anexo1_prueba(ids, plazo_dt)
    return {
        "ok": True,
        "es_prueba": True,
        "ids": ids,
        "n": len(ids),
        "nombre": nombre,
        "plazo": plazo_dt.isoformat(),
        "foto": muestra.get("foto"),
        "source": muestra.get("source"),
        "_kiril_artifact": _xlsx_artifact(nombre, content),
    }


def datos_basicos_inmueble(codigos_inmueble: Any) -> dict[str, Any]:
    """Ficha básica qprnx por CODIGO_INMUEBLE_COMPLETO (pestaña PS)."""
    try:
        codigos = validate_ids(codigos_inmueble, "codigo_inmueble")
    except IdListError as exc:
        return {"ok": False, "error": str(exc), "filas": [], "total": 0}

    database = _db("DB_ALSPM_OTHERS", "ALSPM_OTHERS")
    _require_table(database, "qprnx", "DATOS_BASICOS_INMUEBLES")
    db = sql_ident(database)
    placeholders = in_placeholders(len(codigos))
    sql = f"""
        SELECT *
        FROM {db}.[qprnx].[DATOS_BASICOS_INMUEBLES]
        WHERE CODIGO_INMUEBLE_COMPLETO IN ({placeholders})
    """
    rows, pii_stats = mask_records_with_stats(fetch_all(database, sql, tuple(codigos)))
    key = "CODIGO_INMUEBLE_COMPLETO"
    if rows and key not in rows[0]:
        key = next((k for k in rows[0] if k.lower() == "codigo_inmueble_completo"), key)
    encontrados = {str(row.get(key) or "").strip() for row in rows}
    sin_resultado = [value for value in codigos if value not in encontrados]
    return attach_pii_stats(
        {
            "source": f"{database}.qprnx.DATOS_BASICOS_INMUEBLES",
            "codigos_pedidos": len(codigos),
            "filas": rows,
            "total": len(rows),
            "sin_resultado": sin_resultado,
            "message": None if not sin_resultado else (
                f"{len(sin_resultado)} código(s) de inmueble sin ficha. No inventar datos: escalar."
            ),
        },
        pii_stats,
    )
