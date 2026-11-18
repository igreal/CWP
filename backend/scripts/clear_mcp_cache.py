#!/usr/bin/env python3
"""Vacía la cache Redis de respuestas MCP."""
from __future__ import annotations

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.services.mcp_tool_cache import clear_all_mcp_tool_cache


def main() -> int:
    n = clear_all_mcp_tool_cache()
    print(f"Cache MCP: {n} claves eliminadas.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
