"""Resolución de ID Prinex y detección de intención en turnos de chat."""
from __future__ import annotations

import re

PRINEX_FULL = re.compile(r"\b([A-Z]{2}(?:-[A-Z0-9]{3}){4})\b", re.IGNORECASE)
PRINEX_SHORT = re.compile(r"\b(\d{3}-\d{3})\b")

SEARCH_INTENT = (
    "listado",
    "listar",
    "buscar",
    "búsqueda",
    "busqueda",
    "activos con",
    "activo con",
    "que contengan",
    "que tengan",
    "empiezan por",
    "empiezan con",
    "coincid",
)

FOLLOWUP_INTENT = (
    "okup",
    "ocup",
    "habita",
    "familia",
    "menor",
    "expedient",
    "judicial",
    "juzgad",
    "procurador",
    "tiene ",
    "hay ",
    "cuántos",
    "cuantos",
    "está ",
    "esta ",
    "sigue ",
)


def extract_codigo(text: str) -> str | None:
    matches = PRINEX_FULL.findall(text)
    if matches:
        return max(matches, key=len).upper()
    m = PRINEX_SHORT.search(text)
    if m:
        return m.group(1)
    return None


def extract_fragment(text: str) -> str | None:
    """Fragmento parcial (p. ej. 796) para búsquedas."""
    code = extract_codigo(text)
    if code:
        return code
    m = re.search(r"\b(\d{3})(?:-\d{3})?\b", text)
    if m:
        return m.group(0)
    return None


def is_search_intent(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in SEARCH_INTENT)


def is_followup_intent(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in FOLLOWUP_INTENT)


def ctx_codigo(asset_ctx: str | None) -> str | None:
    if not asset_ctx:
        return None
    return asset_ctx.split("·")[0].strip() or None


def resolve_codigo(user_text: str, asset_ctx: str | None) -> str | None:
    """
    Elige el código Prinex para este turno.
    - Código explícito en el mensaje → siempre gana.
    - Búsqueda/listado → fragmento del mensaje, sin reutilizar contexto previo.
    - Seguimiento (¿está okupado?) → contexto de sesión.
    - Consulta de estado/ficha nueva sin código → None (pedir ID).
    """
    explicit = extract_codigo(user_text)
    if explicit:
        return explicit

    low = user_text.lower()
    previous = ctx_codigo(asset_ctx)

    if is_search_intent(user_text):
        return extract_fragment(user_text)

    if is_followup_intent(user_text) and previous:
        return previous

    fragment = extract_fragment(user_text)
    if fragment and previous:
        prev_digits = previous.replace("-", "")
        frag_digits = fragment.replace("-", "")
        if frag_digits not in prev_digits:
            return fragment

    if any(k in low for k in ("estado", "ficha", "propiedad")) and "activos" not in low:
        return explicit

    return None
