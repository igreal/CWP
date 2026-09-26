#!/usr/bin/env python3
"""MCP Ocupación / GDP · ALS_GDP."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared.db import DatabaseError
from shared.queries import gdp
from shared.sql_ids import IdListError

mcp = FastMCP(
    "Ocupacion",
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("MCP_OCUPACION_PORT", "8104")),
)


def _json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


@mcp.tool(name="get_possession_status")
def get_possession_status(codigo_prinex: str) -> str:
    """Estado posesorio completo: ocupación, servicios, riesgos, negociación e incentivos."""
    try:
        return _json(gdp.get_possession_status(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="get_occupancy_reports")
def get_occupancy_reports(codigo_prinex: str, limit: int = 10) -> str:
    """Informes ocupacionales con observaciones, fechas e informador."""
    try:
        return _json(gdp.get_occupancy_reports(codigo_prinex, limit=min(max(limit, 1), 25)))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="get_asset_registro_catastro")
def get_asset_registro_catastro(codigo_prinex: str) -> str:
    """Referencia catastral, finca registral e inscripción (GDP INMUEBLE)."""
    try:
        return _json(gdp.get_asset_registro_catastro(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="get_posesion")
def get_posesion(codigo_prinex: str) -> str:
    """Ocupación/posesión (retrocompat)."""
    try:
        return _json(gdp.get_posesion(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="list_informes_ocupacionales")
def list_informes_ocupacionales(codigo_prinex: str) -> str:
    """Informes ocupacionales (retrocompat)."""
    try:
        return _json(gdp.list_informes_ocupacionales(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="list_ocupantes")
def list_ocupantes(codigo_prinex: str) -> str:
    """Recuento de ocupantes y menores."""
    try:
        return _json(gdp.list_ocupantes(codigo_prinex))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="resumen_ocupacion_zona")
def resumen_ocupacion_zona(
    localidad: str | int = "",
    provincia: str | int = "",
    cp: str | int = "",
    limite: int | str = 50,
) -> str:
    """Ocupación agregada de una zona (localidad, provincia o CP): filas por activo + resumen con % de ocupados.

    Una sola llamada por zona (muestra acotada, tope 100). El CP admite texto o
    número (46600). Las filas sirven para hojas_ref de excel_escribir.
    No sustituye a get_possession_status por activo.
    """
    try:
        return _json(gdp.resumen_ocupacion_zona(localidad, provincia, cp, limite))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


if __name__ == "__main__":
    mcp.run(transport="sse")
