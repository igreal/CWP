#!/usr/bin/env python3
"""Prueba la conexión con el LLM configurado (Ollama local u otro proveedor).

    docker compose exec backend python scripts/test_llm_connection.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_BACKEND))

from app.services.llm.foundry_client import ping_llm  # noqa: E402


def main() -> int:
    result = ping_llm()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
