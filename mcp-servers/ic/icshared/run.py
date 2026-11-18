"""Arranque común de los MCP de Argos (mismo patrón que el resto de CWP)."""
from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP


def servidor(nombre: str, puerto_defecto: int, instrucciones: str) -> FastMCP:
    port = int(os.getenv("MCP_PORT", puerto_defecto))
    return FastMCP(nombre, instructions=instrucciones, host="0.0.0.0", port=port)


def arrancar(mcp: FastMCP) -> None:
    mcp.run(transport=os.getenv("MCP_TRANSPORT", "sse"))
