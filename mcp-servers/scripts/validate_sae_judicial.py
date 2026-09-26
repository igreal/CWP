#!/usr/bin/env python3
"""Validación rápida list_expedientes_sae tras JOIN judicial."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.queries import sae
from shared.prinex import prinex_match_like_values

PRINEX = sys.argv[1] if len(sys.argv) > 1 else "VI-007-006-001-00C"


def main() -> None:
    exact, likes = prinex_match_like_values(PRINEX)
    out = {
        "prinex": exact,
        "like_values": likes,
        "result": sae.list_expedientes_sae(PRINEX),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
