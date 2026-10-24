"""Versión de CWP leída del fichero VERSION del repo (copiado a /app/VERSION).

Formato: mayor.menor.parche (p. ej. 6.0.3). El parche lo incrementa
``cwp-mac.sh`` en cada compilación, así la consola siempre muestra qué build
corre en Docker.
"""
from __future__ import annotations

import os
from pathlib import Path


def _read_version() -> str:
    for candidate in (os.environ.get("CWP_VERSION_FILE"), "/app/VERSION"):
        if candidate:
            p = Path(candidate)
            if p.exists():
                v = p.read_text(encoding="utf-8").strip()
                if v:
                    return v
    return os.environ.get("CWP_VERSION", "dev")


CWP_VERSION = _read_version()
