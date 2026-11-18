"""Cierre de fase declarado en la skill. El motor solo evalúa; no conoce el proceso."""
from __future__ import annotations

import re
from typing import Any

_EXT_RE = re.compile(r"^\.[a-z0-9]{1,8}$")


def normalize_ext(value: Any) -> str | None:
    text = str(value or "").strip().lower()
    if not text:
        return None
    if not text.startswith("."):
        text = "." + text
    if not _EXT_RE.match(text):
        return None
    return text


def normalize_done_when(raw: Any) -> dict[str, list[str]]:
    """Devuelve solo claves con valor. Vacío = la skill no gobierna el ciclo."""
    if not isinstance(raw, dict):
        return {}
    exts: list[str] = []
    for item in raw.get("product_ext") or []:
        ext = normalize_ext(item)
        if ext and ext not in exts:
            exts.append(ext)
    keys: list[str] = []
    for item in raw.get("context_keys") or []:
        key = str(item or "").strip()
        if key and key not in keys:
            keys.append(key)
    out: dict[str, list[str]] = {}
    if exts:
        out["product_ext"] = exts
    if keys:
        out["context_keys"] = keys
    return out


def skill_done_when(skill: Any) -> dict[str, list[str]]:
    return normalize_done_when(getattr(skill, "done_when", None))


def missing_done_when(
    skill: Any,
    *,
    product_exts: set[str] | list[str],
    present_keys: set[str] | list[str],
) -> dict[str, list[str]]:
    criteria = skill_done_when(skill)
    if not criteria:
        return {}
    have_exts = {normalize_ext(x) or "" for x in product_exts}
    have_exts.discard("")
    present = {str(k).strip() for k in present_keys if str(k).strip()}
    missing: dict[str, list[str]] = {}
    need_ext = criteria.get("product_ext") or []
    if need_ext and not (set(need_ext) & have_exts):
        missing["product_ext"] = list(need_ext)
    need_keys = [k for k in (criteria.get("context_keys") or []) if k not in present]
    if need_keys:
        missing["context_keys"] = need_keys
    return missing


def format_done_when_lines(raw: Any) -> list[str]:
    criteria = normalize_done_when(raw)
    lines: list[str] = []
    if criteria.get("product_ext"):
        lines.append("artefacto producto: " + ", ".join(criteria["product_ext"]))
    if criteria.get("context_keys"):
        lines.append("claves de contexto: " + ", ".join(criteria["context_keys"]))
    return lines


def missing_hint(missing: dict[str, list[str]]) -> str:
    if missing.get("product_ext"):
        return "falta el artefacto " + ", ".join(missing["product_ext"])
    if missing.get("context_keys"):
        return "faltan claves de parada: " + ", ".join(missing["context_keys"])
    return "criterios de fase cubiertos"
