#!/usr/bin/env python3
"""MCP Activos · NewMMT (ALS_NEWMMT)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared.db import DatabaseError
from shared.queries import asset_resolver, dossier, newmmt
from shared.sql_ids import IdListError

mcp = FastMCP(
    "Activos",
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("MCP_ACTIVOS_PORT", "8101")),
)


def _json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


@mcp.tool(name="resolve_asset_id")
def resolve_asset_id(query: str, limit: int = 10) -> str:
    """Resuelve un activo por ID Prinex, fragmento, referencia catastral o dirección postal (calle)."""
    try:
        return _json(asset_resolver.resolve_asset_id(query, limit=min(max(limit, 1), 50)))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="search_activos")
def search_activos(
    codigo_fragment: str = "",
    prefijo: str = "",
    tipologia: str = "",
    provincia: str = "",
    cp: str = "",
    localidad: str = "",
    calle: str = "",
    codigo_match: str = "contains",
    count_only: bool = False,
    limit: int = 20,
) -> str:
    """Busca activos por fragmento de ID Prinex, prefijo AP/VI, provincia, CP, localidad o calle."""
    lim = min(max(limit, 1), 50)
    try:
        data = asset_resolver.search_activos_filtered(
            codigo_fragment=codigo_fragment,
            prefijo=prefijo or None,
            tipologia=tipologia or None,
            provincia=provincia or None,
            cp=cp or None,
            localidad=localidad or None,
            calle=calle or None,
            codigo_match=codigo_match or None,
            count_only=count_only,
            limit=lim,
        )
        if (
            data.get("activos")
            or data.get("total")
            or data.get("prefijo")
            or data.get("tipologia_resuelta")
            or data.get("provincia")
            or data.get("cp")
            or data.get("localidad")
            or data.get("calle")
        ):
            return _json({"source": "resolver", **data})
        frag = (codigo_fragment or "").strip()
        if frag:
            return _json(newmmt.search_activos(frag, limit=lim))
        return _json({"source": "resolver", **data})
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="get_asset_general")
def get_asset_general(codigo_prinex: str) -> str:
    """Ficha estructurada del inmueble (NewMMT RealEstates)."""
    try:
        return _json(newmmt.get_asset_general(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="get_ficha_activo")
def get_ficha_activo(codigo_prinex: str) -> str:
    """Ficha general del inmueble (alias de get_asset_general)."""
    try:
        return _json(newmmt.get_ficha_activo(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="get_asset_full_dossier")
def get_asset_full_dossier(query: str) -> str:
    """Ficha completa en bloques: propiedad, estado inmueble, judicial, registro."""
    try:
        return _json(dossier.get_asset_full_dossier(query))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


if __name__ == "__main__":
    mcp.run(transport="sse")
