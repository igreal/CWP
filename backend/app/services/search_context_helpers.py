"""Contexto acumulativo de búsqueda de inventario (provincia, prefijo, fragmento)."""
from __future__ import annotations

import json
import re
from typing import Any

SEARCH_CTX_KEYS = (
    "prefijo",
    "tipologia",
    "provincia",
    "cp",
    "localidad",
    "codigo_fragment",
    "codigo_match",
)

_TOOL_ARG_MAP = {
    "prefijo": "prefijo",
    "tipologia": "tipologia",
    "provincia": "provincia",
    "cp": "cp",
    "localidad": "localidad",
    "codigo_fragment": "codigo_fragment",
    "codigo_match": "codigo_match",
}

_PRINEX_CODE_RE = re.compile(
    r"^(?:AP|VI)-\d{3}-\d{3}-\d{3}-\d{3}$|^\d{3}-\d{3}$",
    re.IGNORECASE,
)


def empty_search_ctx() -> dict[str, str]:
    return {}


def normalize_search_ctx(raw: dict[str, Any] | None) -> dict[str, str]:
    if not raw:
        return empty_search_ctx()
    out: dict[str, str] = {}
    for key in SEARCH_CTX_KEYS:
        val = raw.get(key)
        if val is None:
            continue
        text = str(val).strip()
        if text:
            out[key] = text
    return out


def merge_search_ctx(
    existing: dict[str, Any] | None,
    updates: dict[str, Any] | None,
) -> dict[str, str]:
    merged = normalize_search_ctx(existing)
    for key, val in normalize_search_ctx(updates).items():
        merged[key] = val
    return merged


def search_ctx_from_tool_args(tool_name: str, args: dict[str, Any]) -> dict[str, str] | None:
    if tool_name != "search_activos":
        return None
    updates: dict[str, str] = {}
    for arg_key, ctx_key in _TOOL_ARG_MAP.items():
        val = args.get(arg_key)
        if val is None:
            continue
        if arg_key == "count_only":
            continue
        text = str(val).strip()
        if text:
            updates[ctx_key] = text
    return updates or None


def infer_search_ctx_from_user_text(text: str) -> dict[str, str]:
    """Extrae criterios simples del mensaje del usuario (heurística conservadora)."""
    low = (text or "").strip().lower()
    updates: dict[str, str] = {}
    if not low:
        return updates

    if low in ("vi", "ap"):
        updates["prefijo"] = low.upper()
    elif low in ("vivienda", "viviendas", "piso", "pisos", "casa", "casas"):
        updates["tipologia"] = "vivienda"
    elif low in ("parking", "parkings", "plaza", "plazas", "garaje", "garajes"):
        updates["tipologia"] = "parking"

    suffix_match = re.search(r"\b(?:acabe|acaban|termina|terminan|finaliza|finalizan)\s+(?:en\s+)?(\d{2,6})\b", low)
    contains_match = re.search(r"\b(?:contenga|contengan|contiene|incluya|incluyen)\s+[\"']?(\d{2,6})[\"']?\b", low)
    if suffix_match:
        updates["codigo_fragment"] = suffix_match.group(1)
        updates["codigo_match"] = "suffix"
    elif contains_match:
        updates["codigo_fragment"] = contains_match.group(1)
        updates["codigo_match"] = "contains"

    cp_match = re.search(r"\bcp\s*(\d{5})\b", low)
    if cp_match:
        updates["cp"] = cp_match.group(1)

    prov_match = re.search(
        r"\b(?:en|de)\s+([a-záéíóúñü][a-záéíóúñü\s\-]{2,40}?)(?:\s*\?|$|\s+que|\s+con|\s+cuyo|\s+cuya)",
        low,
    )
    if prov_match:
        prov = prov_match.group(1).strip(" ?.")
        if prov and prov not in ("vi", "ap", "el", "la", "los", "las"):
            updates["provincia"] = prov.upper()

    return updates


def format_search_ctx_for_prompt(ctx: dict[str, Any] | None) -> str:
    normalized = normalize_search_ctx(ctx)
    if not normalized:
        return "Sin criterios de búsqueda acumulados en esta sesión."
    parts = [f"{key}={value}" for key, value in normalized.items()]
    return "Criterios de búsqueda activos: " + ", ".join(parts)


def looks_like_prinex_code(value: str | None) -> bool:
    text = (value or "").strip()
    if not text:
        return False
    return bool(_PRINEX_CODE_RE.match(text.replace(" ", "")))


def serialize_search_ctx(ctx: dict[str, Any] | None) -> dict[str, str] | None:
    normalized = normalize_search_ctx(ctx)
    return normalized or None


def deserialize_search_ctx(raw: Any) -> dict[str, str] | None:
    if raw is None:
        return None
    if isinstance(raw, dict):
        return serialize_search_ctx(raw)
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return None
        if isinstance(parsed, dict):
            return serialize_search_ctx(parsed)
    return None
