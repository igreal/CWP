#!/usr/bin/env python3
"""Smoke test de queries MCP contra SQL Server configurado en .env."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.queries import asset_resolver, dossier, gdp, newmmt, prinex, sae

TEST_CODE = "VI-007-006-001-00C"
FRAGMENT = "001-00C"


def run(name: str, fn) -> dict:
    try:
        data = fn()
        ok = not (isinstance(data, dict) and data.get("error"))
        has_data = bool(data) and not (
            isinstance(data, dict)
            and data.get("message")
            and not data.get("ficha")
            and not data.get("posesion")
            and not data.get("informes")
            and not data.get("bloques")
            and not data.get("count")
            and not data.get("expedientes_muestra")
        )
        return {"tool": name, "ok": ok, "has_data": has_data, "preview": json.dumps(data, ensure_ascii=False, default=str)[:400]}
    except Exception as exc:
        return {"tool": name, "ok": False, "error": str(exc)}


def main() -> int:
    tests = [
        ("resolve_asset_id", lambda: asset_resolver.resolve_asset_id(FRAGMENT)),
        ("get_asset_general", lambda: newmmt.get_asset_general(TEST_CODE)),
        ("get_possession_status", lambda: gdp.get_possession_status(TEST_CODE)),
        ("get_occupancy_reports", lambda: gdp.get_occupancy_reports(TEST_CODE, 3)),
        ("get_asset_registro_catastro", lambda: gdp.get_asset_registro_catastro(TEST_CODE)),
        ("get_cartera_activo", lambda: prinex.get_cartera_activo(TEST_CODE)),
        ("get_tenant_contract", lambda: prinex.get_tenant_contract(TEST_CODE)),
        ("get_asset_full_dossier", lambda: dossier.get_asset_full_dossier(TEST_CODE)),
        ("list_expedientes_sae", lambda: sae.list_expedientes_sae(TEST_CODE)),
        ("get_expediente_sae", lambda: sae.get_expediente_sae(TEST_CODE, "1")),
    ]
    results = [run(n, f) for n, f in tests]
    print(json.dumps(results, ensure_ascii=False, indent=2))
    failed = sum(1 for r in results if not r.get("ok"))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
