"""Prefijos ID Prinex Aliseda (familia de activo)."""
from __future__ import annotations

import re
import unicodedata

# Prefijo de 2 letras al inicio del ID Prinex → familia de activo
PRINEX_PREFIXES: dict[str, dict[str, object]] = {
    "AP": {
        "label": "Parking",
        "description": "Plaza de garaje, aparcamiento o parking.",
        "aliases": ["parking", "plaza", "garaje", "aparcamiento", "plaza de garaje"],
    },
    "VI": {
        "label": "Vivienda",
        "description": "Unidad residencial: piso, casa, chalet, vivienda.",
        "aliases": ["vivienda", "piso", "casa", "chalet", "residencial", "inmueble residencial"],
    },
}


def _normalize_token(raw: str) -> str:
    text = (raw or "").strip().lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", text).strip()


def resolve_prinex_prefix(
    prefijo: str | None = None,
    tipologia: str | None = None,
) -> tuple[str | None, str | None]:
    """
    Resuelve prefijo Prinex (AP, VI) desde código explícito o término natural.
    Devuelve (codigo_prefijo, etiqueta_legible) o (None, None).
    """
    if prefijo:
        code = prefijo.strip().upper()
        if len(code) >= 2:
            code = code[:2]
        meta = PRINEX_PREFIXES.get(code)
        if meta:
            return code, str(meta["label"])

    if tipologia:
        token = _normalize_token(tipologia)
        for code, meta in PRINEX_PREFIXES.items():
            label_norm = _normalize_token(str(meta["label"]))
            if token == label_norm or label_norm in token:
                return code, str(meta["label"])
            for alias in meta.get("aliases") or []:
                norm_alias = _normalize_token(str(alias))
                if token == norm_alias or norm_alias in token:
                    return code, str(meta["label"])
    return None, None


def glossary_lines() -> list[str]:
    lines: list[str] = []
    for code, meta in PRINEX_PREFIXES.items():
        aliases = ", ".join(meta.get("aliases") or [])
        lines.append(f"{code} = {meta['label']} ({meta.get('description', '')}). Sinónimos: {aliases}.")
    return lines
