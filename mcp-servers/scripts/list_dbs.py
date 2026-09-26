#!/usr/bin/env python3
"""Diagnóstico de visibilidad y acceso a bases en el iHub.

Distingue DB_ID (el nombre resuelve) de HAS_DBACCESS (el login tiene CONNECT).
Sólo lectura de catálogo: ni un SELECT de negocio.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared.config import db_name, sql_config
from shared.db import DatabaseError, fetch_all, fetch_one

TARGETS = [
    ("REPORTING_SAREB", "DB_REPORTING_SAREB", "REPORTING_SAREB"),
    ("EDWH", "DB_EDWH", "EDWH"),
    ("ALSPM_OTHERS", "DB_ALSPM_OTHERS", "ALSPM_OTHERS"),
]

CATALOG_TABLES_SQL = """
SELECT TABLE_CATALOG, TABLE_SCHEMA, TABLE_NAME
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_NAME IN (
        'REP_REO_BALANCE_DAY', 'REP_REO_ALQUILERES_DAY',
        'TSCD_CODIGOS_PROPIOS', 'DATOS_BASICOS_INMUEBLES'
    )
    OR TABLE_NAME LIKE '%REO_BALANCE%'
    OR TABLE_NAME LIKE '%CODIGOS_PROPIOS%'
ORDER BY TABLE_CATALOG, TABLE_NAME
"""

CATALOG_COLUMNS_SQL = """
SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE COLUMN_NAME IN (
        'ID_SAREB', 'COD_INMUEBLE_COMPLETO', 'DES_BUCKET_BALANCE',
        'DES_SUBBUCKET_BALANCE', 'IND_RESERVADO', 'CD_VAYS',
        'CD_PROMOCION_PRNX', 'CD_CONTRATO', 'DEUDA_TOTAL'
    )
ORDER BY TABLE_NAME, COLUMN_NAME
"""

SYSTEM_DBS = {"master", "tempdb", "model", "msdb"}


def _env_name(key: str, default: str) -> str:
    raw = os.getenv(key, "")
    # Variable group no definida: Azure DevOps deja el literal $(nombre).
    if not raw or raw.startswith("$("):
        return default
    return raw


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
    header = "  ".join(c.ljust(widths[c]) for c in columns)
    print(header)
    print("  ".join("-" * widths[c] for c in columns))
    for row in rows:
        print("  ".join(_fmt(row.get(c)).ljust(widths[c]) for c in columns))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cfg = sql_config()
    print(f"Destino: host={cfg.host} driver={cfg.driver} (sin credencial)")
    print()

    try:
        identity = fetch_one(
            "master",
            "SELECT SUSER_SNAME() AS login, USER_NAME() AS usuario, "
            "IS_SRVROLEMEMBER('sysadmin') AS es_sa",
        )
    except DatabaseError as exc:
        print(f"ERROR de conexión a master: {exc}")
        return 1

    identity = identity or {}
    print("=== Identidad ===")
    print(
        f"login={identity.get('login')}  usuario={identity.get('usuario')}  "
        f"es_sa={identity.get('es_sa')}"
    )
    print()

    print("=== Bases visibles (sys.databases) ===")
    dbs = fetch_all(
        "master",
        "SELECT name, state_desc, HAS_DBACCESS(name) AS accesible, "
        "SUSER_SNAME(owner_sid) AS owner FROM sys.databases ORDER BY name",
    )
    _print_table(dbs, ["name", "state_desc", "accesible", "owner"])
    visible = {str(r["name"]) for r in dbs}
    non_system = visible - SYSTEM_DBS
    print()
    if not non_system:
        print(
            "La lista se reduce a master/tempdb/model/msdb: falta VIEW ANY DATABASE "
            "(descartado para usrKiril por la prueba del agente de activos; "
            "revisar si este login es otro)."
        )
    else:
        print(f"Bases de usuario visibles: {len(non_system)}")
    print()

    print("=== Objetivos VAyS: DB_ID vs HAS_DBACCESS ===")
    results: list[dict] = []
    for label, key, default in TARGETS:
        name = _env_name(key, default) or db_name(key, default)
        row = fetch_one(
            "master",
            "SELECT DB_ID(?) AS db_id, HAS_DBACCESS(?) AS accesible",
            (name, name),
        ) or {}
        item = {
            "label": label,
            "name": name,
            "db_id": row.get("db_id"),
            "accesible": row.get("accesible"),
        }
        results.append(item)
        print(
            f"{label:16} name={name}  DB_ID={_fmt(item['db_id'])}  "
            f"HAS_DBACCESS={_fmt(item['accesible'])}"
        )
    print()

    all_ok = all(r["db_id"] is not None and r["accesible"] in (1, True) for r in results)
    all_exist_no_connect = all(
        r["db_id"] is not None and r["accesible"] in (0, False) for r in results
    )
    none_resolve = all(r["db_id"] is None for r in results)

    print("=== Recomendación ===")
    if all_ok:
        print(
            "Las tres bases son accesibles; el fallo está en tablas/esquema, no en el login."
        )
        print()
        print("=== Catálogo de tablas (solo metadatos) ===")
        for r in results:
            name = r["name"]
            print(f"-- {name}")
            try:
                tables = fetch_all(name, CATALOG_TABLES_SQL)
                _print_table(tables, ["TABLE_CATALOG", "TABLE_SCHEMA", "TABLE_NAME"])
                cols = fetch_all(name, CATALOG_COLUMNS_SQL)
                if cols:
                    print("columnas:")
                    _print_table(cols, ["TABLE_NAME", "COLUMN_NAME", "DATA_TYPE"])
            except DatabaseError as exc:
                print(f"  (no se pudo leer INFORMATION_SCHEMA: {exc})")
            print()
    elif all_exist_no_connect:
        names = ", ".join(r["name"] for r in results)
        print(
            f"Las bases se ven pero falta CONNECT: pedir al DBA GRANT CONNECT "
            f"+ db_datareader para el login en: {names}."
        )
    elif none_resolve:
        print(
            "Los nombres no resuelven (DB_ID NULL): o no existen, o no hay VIEW ANY DATABASE. "
            "Si el listado de arriba tiene otras bases de usuario, los nombres reales son "
            "esos: cambiar DB_REPORTING_SAREB / DB_EDWH / DB_ALSPM_OTHERS y añadir las "
            "tres lineas al pipeline, sin las cuales no llegan."
        )
    else:
        print(
            "Resultado mixto. Por cada objetivo: DB_ID NULL = nombre no resuelve; "
            "DB_ID numérico + HAS_DBACCESS 0 = falta GRANT CONNECT; "
            "HAS_DBACCESS 1 = accesible."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
