#!/usr/bin/env python3
"""Sondeo de ALSPM_OTHERS: permisos, tablas, columnas y modo de foto (DT_CARGA).

Solo lectura. No vuelca IDs ni filas de negocio: catálogo + agregados.
Pensado para el host 172.16.3.35 (MSSQL_HOST). Distingue APPEND vs
TRUNCATE/REPLACE con claves únicas y el número de cargas distintas.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared.config import db_name, sql_config
from shared.db import DatabaseError, fetch_all, fetch_one

DATABASE_KEY = "DB_ALSPM_OTHERS"
DATABASE_DEFAULT = "ALSPM_OTHERS"

TABLES = (
    ("dbo", "REP_REO_BALANCE_DAY", "ID_SAREB"),
    ("dbo", "REP_REO_ALQUILERES_DAY", "ID_SAREB"),
    ("dbo", "TSCD_CODIGOS_PROPIOS", "CD_INMUEBLE_COMPLETO"),
    ("qprnx", "DATOS_BASICOS_INMUEBLES", "CODIGO_INMUEBLE_COMPLETO"),
)

REQUIRED_COLUMNS: dict[tuple[str, str], tuple[str, ...]] = {
    ("dbo", "REP_REO_BALANCE_DAY"): (
        "ID_SAREB",
        "COD_INMUEBLE_COMPLETO",
        "DES_BUCKET_BALANCE",
        "DES_SUBBUCKET_BALANCE",
        "IND_RESERVADO",
        "CD_PROMOCION_PRNX",
        "DT_CARGA",
    ),
    ("dbo", "REP_REO_ALQUILERES_DAY"): (
        "CD_FECHA_FOTO",
        "CD_INMUEBLE_COMPLETO",
        "ID_SAREB",
        "CD_CONTRATO",
        "DEUDA_TOTAL",
        "DES_BUCKET_BALANCE",
        "DT_CARGA",
    ),
    ("dbo", "TSCD_CODIGOS_PROPIOS"): (
        "DT_VIGENCIA_FIN",
        "PK_ID_ACTIVO_PRINEX",
        "CD_INMUEBLE_COMPLETO",
        "PK_PRINEX_FUENTE",
        "CD_VAYS",
        "DT_CARGA",
    ),
    ("qprnx", "DATOS_BASICOS_INMUEBLES"): ("CODIGO_INMUEBLE_COMPLETO",),
}

FOTO_TABLES = {
    ("dbo", "REP_REO_BALANCE_DAY"),
    ("dbo", "REP_REO_ALQUILERES_DAY"),
    ("dbo", "TSCD_CODIGOS_PROPIOS"),
}


def _fmt(value: object) -> str:
    if value is None:
        return "NULL"
    return str(value)


def _print_table(rows: list[dict], columns: list[str]) -> None:
    if not rows:
        print("(sin filas)")
        return
    widths = {c: len(c) for c in columns}
    for row in rows:
        for c in columns:
            widths[c] = max(widths[c], len(_fmt(row.get(c))))
    print("  ".join(c.ljust(widths[c]) for c in columns))
    print("  ".join("-" * widths[c] for c in columns))
    for row in rows:
        print("  ".join(_fmt(row.get(c)).ljust(widths[c]) for c in columns))


def _group_unique_indexes(rows: list[dict]) -> list[dict]:
    grouped: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for row in rows:
        name = str(row.get("index_name") or "")
        if name not in grouped:
            grouped[name] = {
                "index_name": name,
                "is_primary_key": row.get("is_primary_key"),
                "is_unique": row.get("is_unique"),
                "columns": [],
            }
            order.append(name)
        col = str(row.get("column_name") or "")
        if col:
            grouped[name]["columns"].append(col)
    return [
        {
            **grouped[name],
            "column_list": ", ".join(grouped[name]["columns"]),
        }
        for name in order
    ]


def verdict_foto(
    *,
    has_dt_carga: bool,
    unique_indexes: list[dict],
    n_cargas: int | None,
    keys_en_varias_cargas: int | None,
) -> tuple[str, str]:
    """Devuelve (codigo, motivo). Sin SQL: se puede testear en seco."""
    if not has_dt_carga:
        return (
            "SIN_DT_CARGA",
            "La tabla no tiene DT_CARGA; no se puede hablar de foto diaria aquí.",
        )

    unique_without_carga = []
    for idx in unique_indexes:
        cols = {str(c).upper() for c in idx.get("columns") or []}
        if cols and "DT_CARGA" not in cols:
            unique_without_carga.append(idx.get("index_name") or idx.get("column_list"))

    if keys_en_varias_cargas and keys_en_varias_cargas > 0:
        return (
            "APPEND",
            "La misma clave de negocio aparece en más de un DT_CARGA. "
            "El MCP tiene que filtrar MAX(DT_CARGA).",
        )

    if n_cargas is not None and n_cargas > 1:
        return (
            "APPEND_SIN_SOLAPE",
            "Hay varias DT_CARGA pero no se solapan las claves. "
            "Tratar como histórico: filtrar la última carga.",
        )

    if unique_without_carga:
        names = ", ".join(str(n) for n in unique_without_carga if n)
        return (
            "REPLACE_POR_CLAVE",
            f"Hay índice único sin DT_CARGA ({names}): no pueden convivir "
            "dos fotos del mismo ID. Encaja con TRUNCATE+INSERT o MERGE. "
            "Si solo hay una carga, confirmar mañana a las 10:00 que n_cargas sigue en 1.",
        )

    if n_cargas == 1:
        return (
            "INCONCLUSO",
            "Una sola DT_CARGA y sin único sobre la clave de negocio. "
            "Puede ser la primera foto de un APPEND. Esperar a la carga de mañana.",
        )

    if n_cargas == 0:
        return ("VACIA", "Tabla sin filas. Aún no ha corrido la carga de las 10:00.")

    return (
        "INCONCLUSO",
        "No hay suficientes señales. Revisar el job [INT]-FOTO_DIARIA_COMPAS.",
    )


def _env_name(key: str, default: str) -> str:
    raw = os.getenv(key, "")
    if not raw or raw.startswith("$("):
        return default
    return raw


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


def _columns(database: str, schema: str, table: str) -> list[dict]:
    return fetch_all(
        database,
        """
        SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
        ORDER BY ORDINAL_POSITION
        """,
        (schema, table),
    )


def _unique_indexes(database: str, schema: str, table: str) -> list[dict]:
    rows = fetch_all(
        database,
        """
        SELECT
            i.name AS index_name,
            i.is_primary_key,
            i.is_unique,
            c.name AS column_name,
            ic.key_ordinal
        FROM sys.indexes i
        JOIN sys.index_columns ic
            ON ic.object_id = i.object_id AND ic.index_id = i.index_id
        JOIN sys.columns c
            ON c.object_id = ic.object_id AND c.column_id = ic.column_id
        JOIN sys.tables t ON t.object_id = i.object_id
        JOIN sys.schemas s ON s.schema_id = t.schema_id
        WHERE s.name = ? AND t.name = ? AND i.is_unique = 1
        ORDER BY i.name, ic.key_ordinal
        """,
        (schema, table),
    )
    return _group_unique_indexes(rows)


def _foto_stats(
    database: str, schema: str, table: str, business_key: str, has_dt_carga: bool
) -> dict[str, Any]:
    qualified = f"[{schema}].[{table}]"
    stats: dict[str, Any] = {"n_rows": None, "n_keys": None}
    row = fetch_one(
        database,
        f"SELECT COUNT(*) AS n_rows, COUNT(DISTINCT [{business_key}]) AS n_keys "
        f"FROM {qualified}",
    ) or {}
    stats["n_rows"] = row.get("n_rows")
    stats["n_keys"] = row.get("n_keys")
    if not has_dt_carga:
        stats["n_cargas"] = None
        stats["primera"] = None
        stats["ultima"] = None
        stats["keys_en_varias_cargas"] = None
        return stats

    carga = fetch_one(
        database,
        f"""
        SELECT
            COUNT(DISTINCT [DT_CARGA]) AS n_cargas,
            MIN([DT_CARGA]) AS primera,
            MAX([DT_CARGA]) AS ultima
        FROM {qualified}
        """,
    ) or {}
    stats["n_cargas"] = carga.get("n_cargas")
    stats["primera"] = carga.get("primera")
    stats["ultima"] = carga.get("ultima")

    multi = fetch_one(
        database,
        f"""
        SELECT COUNT(*) AS n
        FROM (
            SELECT [{business_key}] AS k
            FROM {qualified}
            WHERE [{business_key}] IS NOT NULL
            GROUP BY [{business_key}]
            HAVING COUNT(DISTINCT [DT_CARGA]) > 1
        ) x
        """,
    ) or {}
    stats["keys_en_varias_cargas"] = multi.get("n")
    return stats


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cfg = sql_config()
    database = _env_name(DATABASE_KEY, DATABASE_DEFAULT) or db_name(
        DATABASE_KEY, DATABASE_DEFAULT
    )
    print(f"Destino: host={cfg.host} driver={cfg.driver}  database={database} (sin credencial)")
    print()

    try:
        identity = fetch_one(
            "master",
            "SELECT SUSER_SNAME() AS login, USER_NAME() AS usuario, "
            "IS_SRVROLEMEMBER('sysadmin') AS es_sa",
        )
    except DatabaseError as exc:
        text = str(exc)
        print(f"ERROR de conexión a master: {text}")
        print(f"login intentado={cfg.user}  host={cfg.host}")
        if "18456" in text or "Login failed" in text:
            print(
                "18456: el SQL rechaza usuario/clave. Red OK. "
                "Pedir alta o password de este login en ALSBDINTPROAZ01."
            )
        elif "IM002" in text:
            print("IM002: falta el driver ODBC en el agente.")
        else:
            print(
                "Si es timeout, este host no ve 1433. Lanzar el pipeline en "
                "mdp-devopsaa-pro, no desde el portátil."
            )
        return 1

    identity = identity or {}
    print("=== Identidad ===")
    print(
        f"login={identity.get('login')}  usuario={identity.get('usuario')}  "
        f"es_sa={identity.get('es_sa')}"
    )
    print()

    access = fetch_one(
        "master",
        "SELECT DB_ID(?) AS db_id, HAS_DBACCESS(?) AS accesible",
        (database, database),
    ) or {}
    print("=== Acceso a la base ===")
    print(
        f"name={database}  DB_ID={_fmt(access.get('db_id'))}  "
        f"HAS_DBACCESS={_fmt(access.get('accesible'))}"
    )
    if access.get("db_id") is None:
        print("La base no resuelve en este SQL. Host equivocado o sin VIEW ANY DATABASE.")
        print()
        print("=== Bases visibles ===")
        try:
            dbs = fetch_all(
                "master",
                "SELECT name, state_desc, HAS_DBACCESS(name) AS accesible "
                "FROM sys.databases ORDER BY name",
            )
            _print_table(dbs, ["name", "state_desc", "accesible"])
        except DatabaseError as exc:
            print(f"(no se pudo listar sys.databases: {exc})")
        return 1
    if access.get("accesible") not in (1, True):
        print("Falta GRANT CONNECT + db_datareader para este login en ALSPM_OTHERS.")
        return 1
    print("CONNECT: sí")
    print()

    summaries: list[dict[str, Any]] = []
    all_columns_ok = True

    for schema, table, business_key in TABLES:
        print(f"=== {database}.{schema}.{table} ===")
        try:
            exists = _table_exists(database, schema, table)
        except DatabaseError as exc:
            print(f"ERROR leyendo catálogo: {exc}")
            return 1
        if not exists:
            print("NO EXISTE")
            summaries.append(
                {
                    "tabla": f"{schema}.{table}",
                    "existe": "no",
                    "veredicto": "AUSENTE",
                    "motivo": "La tabla no está en este host/base.",
                }
            )
            print()
            continue

        cols = _columns(database, schema, table)
        col_names = {str(c["COLUMN_NAME"]).upper() for c in cols}
        required = REQUIRED_COLUMNS[(schema, table)]
        missing = [c for c in required if c.upper() not in col_names]
        extra_dt = "DT_CARGA" in col_names
        if missing:
            all_columns_ok = False
        print("columnas requeridas por el MCP:")
        _print_table(
            [
                {
                    "columna": c,
                    "presente": "sí" if c.upper() in col_names else "NO",
                }
                for c in required
            ],
            ["columna", "presente"],
        )
        if extra_dt and "DT_CARGA" not in required:
            print("DT_CARGA presente (no la usa hoy el MCP).")
        print()

        indexes = _unique_indexes(database, schema, table)
        print("índices únicos / PK:")
        if indexes:
            _print_table(
                [
                    {
                        "index_name": i["index_name"],
                        "pk": i["is_primary_key"],
                        "columns": i["column_list"],
                    }
                    for i in indexes
                ],
                ["index_name", "pk", "columns"],
            )
        else:
            print("(ninguno)")
        print()

        foto: dict[str, Any] = {}
        codigo, motivo = "N/A", "No es tabla de foto diaria."
        if (schema, table) in FOTO_TABLES:
            try:
                foto = _foto_stats(
                    database, schema, table, business_key, extra_dt
                )
            except DatabaseError as exc:
                print(f"ERROR en agregados (¿falta SELECT?): {exc}")
                codigo, motivo = "SIN_SELECT", str(exc)
            else:
                print("agregados (sin IDs):")
                _print_table(
                    [
                        {
                            "n_rows": foto.get("n_rows"),
                            "n_keys": foto.get("n_keys"),
                            "n_cargas": foto.get("n_cargas"),
                            "primera": foto.get("primera"),
                            "ultima": foto.get("ultima"),
                            "keys_multi_carga": foto.get("keys_en_varias_cargas"),
                        }
                    ],
                    [
                        "n_rows",
                        "n_keys",
                        "n_cargas",
                        "primera",
                        "ultima",
                        "keys_multi_carga",
                    ],
                )
                codigo, motivo = verdict_foto(
                    has_dt_carga=extra_dt,
                    unique_indexes=indexes,
                    n_cargas=_as_int(foto.get("n_cargas")),
                    keys_en_varias_cargas=_as_int(foto.get("keys_en_varias_cargas")),
                )
                print(f"veredicto foto: {codigo}")
                print(f"  {motivo}")
        else:
            try:
                count = fetch_one(
                    database,
                    f"SELECT COUNT(*) AS n FROM [{schema}].[{table}]",
                ) or {}
                print(f"filas: {count.get('n')}")
                codigo, motivo = "PRESENTE", "Ficha qprnx localizada en este host."
            except DatabaseError as exc:
                print(f"ERROR contando filas: {exc}")
                codigo, motivo = "SIN_SELECT", str(exc)

        summaries.append(
            {
                "tabla": f"{schema}.{table}",
                "existe": "sí",
                "columnas_ok": "sí" if not missing else f"faltan: {', '.join(missing)}",
                "veredicto": codigo,
                "motivo": motivo,
            }
        )
        print()

    print("=== Resumen ===")
    _print_table(
        summaries,
        ["tabla", "existe", "columnas_ok", "veredicto"]
        if any("columnas_ok" in s for s in summaries)
        else ["tabla", "existe", "veredicto"],
    )
    print()
    print("=== Decisión MCP ===")
    if not all_columns_ok:
        print("Hay columnas que el MCP espera y no están. No adaptar la query a ciegas.")
    fotos = [s for s in summaries if s["tabla"].startswith("dbo.")]
    codes = {s["veredicto"] for s in fotos}
    if "APPEND" in codes or "APPEND_SIN_SOLAPE" in codes:
        print("El MCP ya filtra MAX(DT_CARGA) en las tres tablas dbo.")
    elif "REPLACE_POR_CLAVE" in codes and codes <= {"REPLACE_POR_CLAVE", "AUSENTE"}:
        print(
            "Las fotos parecen reemplazo diario. El MCP filtra MAX(DT_CARGA) "
            "por si el job pasa a APPEND."
        )
    elif "INCONCLUSO" in codes or "VACIA" in codes:
        print(
            "Aún no se puede cerrar APPEND vs TRUNCATE. El MCP ya filtra "
            "MAX(DT_CARGA). Relanzar este script después de las 10:00 del "
            "día siguiente para confirmar."
        )
    qprnx = next(
        (s for s in summaries if s["tabla"] == "qprnx.DATOS_BASICOS_INMUEBLES"),
        None,
    )
    if qprnx and qprnx["veredicto"] == "PRESENTE":
        print("qprnx.DATOS_BASICOS_INMUEBLES está aquí: datos_basicos_inmueble encaja.")
    elif qprnx:
        print(f"qprnx.DATOS_BASICOS_INMUEBLES: {qprnx['veredicto']} — {qprnx['motivo']}")
    return 0


def _as_int(value: object) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


if __name__ == "__main__":
    raise SystemExit(main())
