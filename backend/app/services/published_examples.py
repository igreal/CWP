"""Cadenas que publicamos como formato de ejemplo. No son datos.

El modelo las ve en las descripciones y tiende a pegarlas como valor, igual
que antes pegaba un identificador real. Una sola lista: las descripciones que
las muestran, el test que vigila el catálogo, y la validación que las rechaza.

No sabe qué es un código de inmueble. Solo qué cadenas hemos publicado.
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

_SKIP_ARG_KEYS = {
    "content_base64",
    "_content_base64",
    "hojas_payload",
    "file_id",
    "_kiril_artifact",
}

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
    """Marcadores que el valor es o contiene. Los más largos ganan: no se nombra el prefijo."""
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
    """Si ya está el largo, no menciones el prefijo que vive dentro."""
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


def published_examples_args_error(args: dict[str, Any] | None) -> str | None:
    """Recorre argumentos de tool. None si no hay marcadores publicados."""
    if not isinstance(args, dict):
        return None
    for key, val in args.items():
        if key in _SKIP_ARG_KEYS:
            continue
        hits = markers_in_value(val)
        if hits:
            return f"{key}: {published_examples_error(hits)}"
    return None
