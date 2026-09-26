#!/usr/bin/env python3
"""Smoke test de las tools MCP registradas en Kiril."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.models.mcp_server import McpServer
from app.services.mcp_client import call_mcp_tool, ping_server

# Activo de referencia (NEWMMT + GDP + SAE)
PRIMARY = "VI-007-006-001-00C"
# Prinex con cartera conocida en introspección
PRINEX = "PZ-000-000-139-698"
FRAGMENT = "001-00C"

TOOL_CALLS: list[tuple[str, str, dict]] = [
    # activos (5)
    ("activos", "resolve_asset_id", {"query": FRAGMENT, "limit": 5}),
    ("activos", "search_activos", {"codigo_fragment": FRAGMENT, "limit": 5}),
    ("activos", "get_asset_general", {"codigo_prinex": PRIMARY}),
    ("activos", "get_ficha_activo", {"codigo_prinex": PRIMARY}),
    ("activos", "get_asset_full_dossier", {"query": PRIMARY}),
    # prinex (3)
    ("prinex", "get_cartera_activo", {"codigo_prinex": PRINEX}),
    ("prinex", "list_estados_activo", {"codigo_prinex": PRINEX}),
    ("prinex", "get_tenant_contract", {"codigo_prinex": PRIMARY}),
    # judicial (2)
    ("judicial", "list_expedientes_sae", {"codigo_prinex": PRIMARY}),
    ("judicial", "get_expediente_sae", {"codigo_prinex": PRIMARY, "expediente_id": "1"}),
    # ocupacion (4 activas + 2 legacy opcionales)
    ("ocupacion", "get_possession_status", {"codigo_prinex": PRIMARY}),
    ("ocupacion", "get_occupancy_reports", {"codigo_prinex": PRIMARY, "limit": 3}),
    ("ocupacion", "get_asset_registro_catastro", {"codigo_prinex": PRIMARY}),
    ("ocupacion", "list_ocupantes", {"codigo_prinex": PRIMARY}),
    # sareb / DE-VAYS (2)
    ("sareb", "query_bucket_vays", {"ids_sareb": "261939,16226"}),
    ("sareb", "datos_basicos_inmueble", {"codigos_inmueble": "CH-000-042-043-722"}),
]


def _has_data(data: dict) -> bool:
    if not data or data.get("error"):
        return False
    if data.get("count", 0) > 0:
        return True
    if data.get("tiene_expedientes"):
        return True
    if data.get("exists") is True and data.get("bloques"):
        return True
    for key in (
        "activos",
        "matches",
        "ficha",
        "carteras",
        "estados_por_cartera",
        "expedientes",
        "expedientes_muestra",
        "expediente",
        "posesion",
        "informes",
        "ocupantes",
        "registro_catastro",
        "contrato",
        "bloques",
        "total",
        "normalized_id",
        "filas",
    ):
        val = data.get(key)
        if val:
            if isinstance(val, list) and len(val) > 0:
                return True
            if isinstance(val, dict) and val:
                return True
            if not isinstance(val, (list, dict)):
                return True
    if data.get("total") is not None and data.get("total", 0) > 0:
        return True
    return False


def main() -> int:
    db = SessionLocal()
    servers = {s.slug: s for s in db.query(McpServer).all()}
    results: list[dict] = []

    for slug in ("activos", "prinex", "judicial", "ocupacion", "sareb"):
        server = servers.get(slug)
        if not server:
            results.append({"server": slug, "ping": False, "error": "no registrado en Kiril"})
            continue
        ping = ping_server(server)
        results.append({"server": slug, "ping": ping.get("ok"), "ping_detail": ping})

    for slug, tool, args in TOOL_CALLS:
        server = servers.get(slug)
        row: dict = {"server": slug, "tool": tool, "args": args}
        if not server:
            row.update({"ok": False, "error": "servidor no registrado"})
            results.append(row)
            continue
        try:
            res = call_mcp_tool(server, tool, args)
            data = res.get("data") if isinstance(res.get("data"), dict) else {}
            err = (data or {}).get("error") or res.get("error")
            row["ok"] = res.get("ok") and not err
            row["has_data"] = _has_data(data or {})
            row["message"] = (data or {}).get("message")
            row["error"] = err
            if row["ok"] and not row["has_data"] and not row.get("message"):
                row["status"] = "OK_SIN_DATOS"
            elif row["ok"] and row["has_data"]:
                row["status"] = "OK_CON_DATOS"
            elif row["ok"]:
                row["status"] = "OK_VACIO"
            else:
                row["status"] = "ERROR"
            preview = json.dumps(data, ensure_ascii=False, default=str)[:300]
            row["preview"] = preview
        except Exception as exc:
            row.update({"ok": False, "status": "EXCEPTION", "error": str(exc)})
        results.append(row)

    db.close()

    tool_rows = [r for r in results if "tool" in r]
    pings = [r for r in results if "ping" in r and "tool" not in r]
    summary = {
        "tools_total": len(tool_rows),
        "tools_ok": sum(1 for r in tool_rows if r.get("ok")),
        "tools_with_data": sum(1 for r in tool_rows if r.get("has_data")),
        "tools_error": sum(1 for r in tool_rows if r.get("status") == "ERROR"),
        "servers_up": sum(1 for r in pings if r.get("ping")),
    }
    print(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2, default=str))

    failed = sum(1 for r in pings if r.get("ping") is False) + sum(
        1 for r in tool_rows if r.get("status") == "ERROR"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
