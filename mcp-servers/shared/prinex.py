"""Utilidades ID Prinex."""
from __future__ import annotations

import re

from shared.sql_ids import require_identifier

# Formato Aliseda: XX-000-000-000-00C (último segmento puede ser alfanumérico)
PRINEX_FULL = re.compile(
    r"\b([A-Z]{2}(?:-[A-Z0-9]{3}){4})\b",
    re.IGNORECASE,
)
PRINEX_SHORT = re.compile(r"\b(\d{3}-\d{3})\b")
PRINEX_DIGITS = re.compile(r"\b(\d{6,12})\b")


def normalize_codigo(raw: str) -> str:
    return raw.strip().upper().replace(" ", "")


def extract_codigo(text: str) -> str | None:
    text = text.strip()
    full_matches = PRINEX_FULL.findall(text)
    if full_matches:
        return normalize_codigo(max(full_matches, key=len))
    m = PRINEX_SHORT.search(text)
    if m:
        return normalize_codigo(m.group(1))
    m = PRINEX_DIGITS.search(text)
    if m and len(m.group(1)) >= 6:
        digits = m.group(1)
        return f"{digits[-6:-3]}-{digits[-3:]}"
    return None


def sql_like_patterns(codigo: str) -> tuple[str, str, str]:
    """Patrones LIKE: exacto, contiene código completo, o sufijo (últimos 2 segmentos)."""
    require_identifier(codigo)
    codigo = normalize_codigo(codigo)
    extracted = extract_codigo(codigo) or codigo
    parts = [p for p in extracted.split("-") if p]
    if len(parts) >= 2:
        suffix = f"{parts[-2]}-{parts[-1]}"
    else:
        digits = extracted.replace("-", "")[-6:]
        suffix = f"{digits[:3]}-{digits[3:]}" if len(digits) >= 6 else extracted
    return extracted, f"%{extracted}%", f"%{suffix}%"


def prinex_match_like_values(codigo: str) -> tuple[str, tuple[str, ...]]:
    """Valores de búsqueda Prinex; evita sufijos demasiado genéricos en códigos completos."""
    exact, like_full, like_suffix = sql_like_patterns(codigo)
    parts = [p for p in exact.split("-") if p]
    if len(parts) >= 5:
        return exact, (exact, like_full)
    if len(parts) == 4:
        triple_suffix = f"%{parts[-3]}-{parts[-2]}-{parts[-1]}%"
        return exact, (exact, like_full, triple_suffix)
    return exact, (exact, like_full, like_suffix)


def match_priority_case(column: str) -> str:
    """Expresión CASE para priorizar exacto > parcial > sufijo."""
    col = f"CAST({column} AS NVARCHAR(200))"
    return f"CASE WHEN {col} = ? THEN 0 WHEN {col} LIKE ? THEN 1 ELSE 2 END"


def match_order_sql(column: str) -> str:
    """ORDER BY con prioridad de coincidencia Prinex."""
    return f"ORDER BY {match_priority_case(column)}"


def where_params(exact: str, like_full: str, like_suffix: str) -> tuple[str, str, str, str, str]:
    """Parámetros WHERE + ORDER BY (exact, like_full, like_suffix, exact, like_full)."""
    return (exact, like_full, like_suffix, exact, like_full)
