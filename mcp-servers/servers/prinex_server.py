#!/usr/bin/env python3
"""MCP Prinex · ANT_ANPRPROPDB + ALSPX."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared.db import DatabaseError
from shared.queries import prinex
from shared.sql_ids import IdListError

mcp = FastMCP(
    "Prinex",
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("MCP_PRINEX_PORT", "8102")),
)


def _json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


@mcp.tool(name="get_cartera_activo")
def get_cartera_activo(codigo_prinex: str) -> str:
    """Datos del activo en cartera Prinex (Anticipa y Aliseda)."""
    try:
        return _json(prinex.get_cartera_activo(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="list_estados_activo")
def list_estados_activo(codigo_prinex: str) -> str:
    """Estados operativos del activo en cartera."""
    try:
        return _json(prinex.list_estados_activo(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="get_tenant_contract")
def get_tenant_contract(codigo_prinex: str) -> str:
    """Contrato de alquiler / ex-tenant (Prinex + GDP)."""
    try:
        return _json(prinex.get_tenant_contract(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


if __name__ == "__main__":
    mcp.run(transport="sse")
