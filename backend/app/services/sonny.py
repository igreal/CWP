"""Kiril · Sonny: semilla del avatar de matriz de puntos de cada agente.

El avatar se dibuja en la consola a partir de una semilla determinista: el slug del agente y,
si en su ficha se eligió otra variante, ``response_config.sonny_variante``.
"""
from __future__ import annotations

from typing import Any


def sonny_seed(agent: Any) -> str | None:
    if agent is None:
        return None
    slug = getattr(agent, "slug", None) or ""
    rc = getattr(agent, "response_config", None) or {}
    try:
        v = int(rc.get("sonny_variante") or 0)
    except (TypeError, ValueError):
        v = 0
    return f"{slug}#{v}" if v else slug
