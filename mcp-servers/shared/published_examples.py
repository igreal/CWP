"""Copia de las cadenas publicadas como formato de ejemplo.

Kiril es la fuente que consumen descripciones, test y validación de argumentos.
Esta copia vive en la imagen MCP para que validate_ids rechace lo mismo.
test_tool_descriptions_no_real_ids.py exige que las dos tuplas sean idénticas.
"""
from __future__ import annotations

import re
from typing import Any

EXAMPLE_CODE_FORMAT = "XX-000-000-000-000"
EXAMPLE_CODE_FORMAT_SHORT = "XX-000-000-000"
EXAMPLE_CODE_PREFIX = "XX"

PUBLISHED_EXAMPLE_MARKERS: tuple[str, ...] = (
    EXAMPLE_CODE_FORMAT,
    EXAMPLE_CODE_FORMAT_SHORT,
    EXAMPLE_CODE_PREFIX,
)

_SPLIT_RE = re.compile(r"[,;\s]+")


def _same(left: str, right: str) -> bool:
    return left.casefold() == right.casefold()


def _token_boundary_re(marker: str) -> re.Pattern[str]:
    return re.compile(
        r"(?<![A-Za-z0-9])" + re.escape(marker) + r"(?![A-Za-z0-9])",
        re.IGNORECASE,
    )


def _tokens(text: str) -> list[str]:
    return [part.strip().strip("'\"") for part in _SPLIT_RE.split(text) if part.strip()]


def markers_in_value(raw: Any) -> list[str]:
    if raw is None or isinstance(raw, (bool, int, float)):
        return []
    if isinstance(raw, dict):
        if "desde" in raw and "columna" in raw:
            return []
        found: list[str] = []
        for item in raw.values():
            found.extend(markers_in_value(item))
        return _unique(found)
    if isinstance(raw, (list, tuple)):
        found = []
        for item in raw:
            found.extend(markers_in_value(item))
        return _unique(found)
    text = str(raw).strip()
    if not text:
        return []
    tokens = _tokens(text)
    found = []
    for marker in sorted(PUBLISHED_EXAMPLE_MARKERS, key=len, reverse=True):
        if any(_same(token, marker) for token in tokens):
            found.append(marker)
            continue
        if marker.count("-") >= 2 and _token_boundary_re(marker).search(text):
            found.append(marker)
    return _collapse_prefixes(found)


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        key = value.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(value)
    return out


def _collapse_prefixes(markers: list[str]) -> list[str]:
    kept: list[str] = []
    for marker in markers:
        if any(
            marker != other and marker.casefold() in other.casefold()
            for other in markers
        ):
            continue
        kept.append(marker)
    return kept


def published_examples_error(markers: list[str]) -> str:
    named = ", ".join(f"«{item}»" for item in markers)
    verbo = "son ejemplos" if len(markers) > 1 else "es un ejemplo"
    return (
        f"{named} {verbo} de formato, no un valor real. "
        "El dato lo aporta el usuario, el contexto o un paso anterior "
        '({"desde":"paso:N","columna":"..."}).'
    )
