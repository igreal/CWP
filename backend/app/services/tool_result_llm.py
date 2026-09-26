"""Compacta resultados de tools para el siguiente turno del LLM.

El JSON completo se persiste en ``pasos/N.json`` y en la traza. Al modelo solo
se reinyecta un resumen si el payload supera el tope: mantiene ``ok`` / ``total``
/ ids y una muestra, y avisa que las filas siguen en el paso para ``hojas_ref``.

No conoce nombres de proceso ni de tool. Compacta por tamaño y forma
(``filas`` / ``celdas`` / ``rows``).
"""
from __future__ import annotations

import json
from typing import Any

from app.core.config import settings
from app.services.mcp_artifacts import locate_result_table, result_column_names

# Aliases de plataforma (tests y callers). El valor vivo está en settings.
LLM_TOOL_RESULT_MAX_CHARS = settings.CHAT_LLM_TOOL_RESULT_MAX_CHARS
CYCLE_TOOL_RESULT_MAX_CHARS = settings.CYCLE_TOOL_RESULT_MAX_CHARS
CLIP_SUFFIX = "\n…[resultado recortado]"

_TABLE_STRIP_MIN_CHARS = 8_000
_SAMPLE_ROWS = 2
_SAMPLE_MAX_CHARS = 4_000
_WIDE_COL_THRESHOLD = 24
_SAMPLE_PROJECT_COLS = 16
_COLUMNAS_LLM_CAP = 80
_RECUENTOS_MAX_COLS = 10
_RECUENTOS_MAX_UNIQUES = 15
_RECUENTOS_MIN_UNIQUES = 2

_AVISO_COMPACTO = (
    "Las filas completas no van al modelo; están en este paso. "
    "Para un Excel o un cruce, nombra el paso con hojas_ref o "
    "{desde: paso:N, columna}. No copies celdas."
)


def _json_len(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False, default=str))


def clip_tool_content(content: str, *, limit: int) -> str:
    if not content or len(content) <= limit:
        return content
    keep = max(0, limit - len(CLIP_SUFFIX))
    return content[:keep] + CLIP_SUFFIX


def _sample_filas(filas: list[Any], names: list[str]) -> list[Any]:
    sample = list(filas[:_SAMPLE_ROWS])
    wide = len(names) > _WIDE_COL_THRESHOLD or _json_len(sample) > _SAMPLE_MAX_CHARS
    if not wide:
        return sample
    keep_n = min(_SAMPLE_PROJECT_COLS, len(names) or _SAMPLE_PROJECT_COLS)
    keep = names[:keep_n]
    projected: list[Any] = []
    for row in sample:
        if isinstance(row, dict):
            projected.append({key: row.get(key) for key in keep})
        elif isinstance(row, (list, tuple)):
            projected.append(list(row[:keep_n]))
        else:
            projected.append(row)
    return projected


def _low_cardinality_counts(filas: list[Any], names: list[str]) -> dict[str, dict[str, int]]:
    if not filas or not names or not all(isinstance(row, dict) for row in filas):
        return {}
    out: dict[str, dict[str, int]] = {}
    for col in names[:_RECUENTOS_MAX_COLS]:
        counts: dict[str, int] = {}
        overflow = False
        for row in filas:
            val = row.get(col)
            key = "(vacío)" if val is None or val == "" else str(val)
            counts[key] = counts.get(key, 0) + 1
            if len(counts) > _RECUENTOS_MAX_UNIQUES:
                overflow = True
                break
        if overflow:
            continue
        if _RECUENTOS_MIN_UNIQUES <= len(counts) <= _RECUENTOS_MAX_UNIQUES:
            out[col] = counts
    return out


def _compact_table(parsed: dict[str, Any], *, limit: int) -> bool:
    located = locate_result_table(parsed)
    if located is None:
        return False
    inner, key, rows = located
    if not rows:
        return False
    rows_chars = _json_len(rows)
    if rows_chars <= min(_TABLE_STRIP_MIN_CHARS, max(limit // 2, 1)):
        return False
    names = result_column_names(rows)
    inner.pop(key, None)
    inner["filas_en_paso"] = len(rows)
    inner["filas_muestra"] = _sample_filas(rows, names)
    if names:
        inner["columnas"] = names[:_COLUMNAS_LLM_CAP]
        if len(names) > _COLUMNAS_LLM_CAP:
            inner["columnas_n"] = len(names)
    recuentos = _low_cardinality_counts(rows, names)
    if recuentos:
        inner["recuentos"] = recuentos
    prev = inner.get("aviso")
    if isinstance(prev, str) and prev.strip():
        inner["aviso"] = f"{prev.strip()} {_AVISO_COMPACTO}"
    else:
        inner["aviso"] = _AVISO_COMPACTO
    return True


def compact_tool_result_for_llm(content: str, *, limit: int | None = None) -> str:
    """Resume tabular grande para el LLM. Si cabe en ``limit``, devuelve el original."""
    if limit is None:
        from app.services.platform_runtime_settings import get_int

        limit = get_int("chat_llm_tool_result_max_chars")
    if not content or len(content) <= limit:
        return content
    try:
        parsed = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return clip_tool_content(content, limit=limit)
    if not isinstance(parsed, dict):
        return clip_tool_content(content, limit=limit)
    _compact_table(parsed, limit=limit)
    dumped = json.dumps(parsed, ensure_ascii=False, default=str)
    if len(dumped) <= limit:
        return dumped
    return clip_tool_content(dumped, limit=limit)
