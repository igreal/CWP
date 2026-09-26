#!/usr/bin/env python3
"""MCP Judicial / SAE · alssae-SAE_ALISEDA."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared.db import DatabaseError
from shared.queries import sae
from shared.sql_ids import IdListError

mcp = FastMCP(
    "Judicial",
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("MCP_JUDICIAL_PORT", "8103")),
)


def _json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


@mcp.tool(name="list_expedientes_sae")
def list_expedientes_sae(codigo_prinex: str) -> str:
    """Lista expedientes judiciales del activo: tipo, fase, juzgado."""
    try:
        return _json(sae.list_expedientes_sae(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="get_expediente_sae")
def get_expediente_sae(codigo_prinex: str, expediente_id: str) -> str:
    """Detalle de un expediente judicial concreto."""
    try:
        return _json(sae.get_expediente_sae(codigo_prinex, expediente_id))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


if __name__ == "__main__":
    mcp.run(transport="sse")
