"""Ajustes globales de motor: env (.env) + overlay persistido en Ajustes.

El .env es el valor de arranque. Lo que se guarda en Ajustes vive en
``platform_runtime_settings`` y gana sin reiniciar el backend.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.platform_runtime import PLATFORM_RUNTIME_ROW_ID, PlatformRuntimeSettings

_CACHE_TTL_S = 15.0
_overrides_cache: dict[str, int] | None = None
_overrides_at = 0.0


@dataclass(frozen=True)
class Knob:
    key: str
    settings_attr: str
    lo: int
    hi: int


KNOBS: tuple[Knob, ...] = (
    Knob("chat_llm_max_tool_rounds", "CHAT_LLM_MAX_TOOL_ROUNDS", 1, 50),
    Knob("chat_llm_max_tools_per_round", "CHAT_LLM_MAX_TOOLS_PER_ROUND", 1, 20),
    Knob("chat_llm_max_tokens", "CHAT_LLM_MAX_TOKENS", 16, 128_000),
    Knob("chat_llm_tool_result_max_chars", "CHAT_LLM_TOOL_RESULT_MAX_CHARS", 2_000, 200_000),
    Knob("runs_max_rounds_per_advance_min", "RUNS_MAX_ROUNDS_PER_ADVANCE_MIN", 1, 20),
    Knob("runs_max_rounds_per_advance_max", "RUNS_MAX_ROUNDS_PER_ADVANCE_MAX", 10, 200),
    Knob("runs_max_rounds_per_advance", "RUNS_MAX_ROUNDS_PER_ADVANCE", 1, 200),
    Knob("runs_default_max_turns", "RUNS_DEFAULT_MAX_TURNS", 1, 500),
    Knob("runs_control_reminder_rounds_before_limit", "RUNS_CONTROL_REMINDER_ROUNDS_BEFORE_LIMIT", 0, 20),
    Knob("runs_control_text_only_extra_rounds", "RUNS_CONTROL_TEXT_ONLY_EXTRA_ROUNDS", 0, 5),
    Knob("cycle_tool_result_max_chars", "CYCLE_TOOL_RESULT_MAX_CHARS", 8_000, 500_000),
    Knob("runs_close_grace_hours", "RUNS_CLOSE_GRACE_HOURS", 1, 720),
    Knob("knowledge_read_max_chars", "KNOWLEDGE_READ_MAX_CHARS", 500, 200_000),
)

KNOB_BY_KEY = {k.key: k for k in KNOBS}


def invalidate_overrides_cache() -> None:
    global _overrides_cache, _overrides_at
    _overrides_cache = None
    _overrides_at = 0.0


def _clamp(value: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, value))


def _as_int(raw: Any) -> int | None:
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def env_defaults() -> dict[str, int]:
    return {knob.key: int(getattr(settings, knob.settings_attr)) for knob in KNOBS}


def load_overrides(db: Session) -> dict[str, int]:
    try:
        row = (
            db.query(PlatformRuntimeSettings)
            .filter(PlatformRuntimeSettings.id == PLATFORM_RUNTIME_ROW_ID)
            .first()
        )
    except Exception:
        db.rollback()
        return {}
    raw = row.values if row is not None and isinstance(row.values, dict) else {}
    out: dict[str, int] = {}
    for key, value in raw.items():
        parsed = _as_int(value)
        if parsed is not None and key in KNOB_BY_KEY:
            out[key] = parsed
    return out


def _cached_overrides(db: Session | None = None) -> dict[str, int]:
    global _overrides_cache, _overrides_at
    now = time.monotonic()
    if db is None and _overrides_cache is not None and now - _overrides_at < _CACHE_TTL_S:
        return _overrides_cache
    session = db
    owned = False
    try:
        if session is None:
            from app.core.database import SessionLocal

            session = SessionLocal()
            owned = True
        loaded = load_overrides(session)
    except Exception:
        loaded = _overrides_cache or {}
    finally:
        if owned and session is not None:
            session.close()
    _overrides_cache = loaded
    _overrides_at = now
    return loaded


def _bounds_for(key: str, merged: dict[str, int]) -> tuple[int, int]:
    knob = KNOB_BY_KEY[key]
    if key == "runs_max_rounds_per_advance":
        lo = merged.get("runs_max_rounds_per_advance_min", knob.lo)
        hi = merged.get("runs_max_rounds_per_advance_max", knob.hi)
        if hi < lo:
            hi = lo
        return lo, hi
    return knob.lo, knob.hi


def effective_map(db: Session | None = None) -> dict[str, int]:
    """Defaults de .env + overlay de Ajustes, acotados."""
    merged = env_defaults()
    merged.update(_cached_overrides(db))
    out: dict[str, int] = {}
    for knob in KNOBS:
        lo, hi = _bounds_for(knob.key, merged)
        out[knob.key] = _clamp(int(merged[knob.key]), lo, hi)
    return out


def get_int(key: str, db: Session | None = None) -> int:
    if key not in KNOB_BY_KEY:
        raise KeyError(key)
    return effective_map(db)[key]


class PlatformRuntimeError(ValueError):
    pass


def apply_overrides(
    db: Session,
    payload: dict[str, Any],
    *,
    user_id: str | None = None,
) -> dict[str, int]:
    """Fusiona el payload (parcial) sobre el overlay y lo persiste."""
    current = load_overrides(db)
    incoming: dict[str, int] = {}
    unknown = [k for k in payload if k not in KNOB_BY_KEY and payload[k] is not None]
    if unknown:
        raise PlatformRuntimeError(f"Campos no editables: {', '.join(sorted(unknown))}")
    for key, raw in payload.items():
        if raw is None:
            current.pop(key, None)
            continue
        parsed = _as_int(raw)
        if parsed is None:
            raise PlatformRuntimeError(f"«{key}» debe ser un número entero.")
        incoming[key] = parsed
    tentative = {**env_defaults(), **current, **incoming}
    rounds_min = _clamp(
        tentative["runs_max_rounds_per_advance_min"],
        KNOB_BY_KEY["runs_max_rounds_per_advance_min"].lo,
        KNOB_BY_KEY["runs_max_rounds_per_advance_min"].hi,
    )
    rounds_max = _clamp(
        tentative["runs_max_rounds_per_advance_max"],
        KNOB_BY_KEY["runs_max_rounds_per_advance_max"].lo,
        KNOB_BY_KEY["runs_max_rounds_per_advance_max"].hi,
    )
    if rounds_max < rounds_min:
        raise PlatformRuntimeError("El máximo de rondas por avance no puede ser menor que el mínimo.")
    stored: dict[str, int] = {}
    for key, value in {**current, **incoming}.items():
        lo, hi = (
            (rounds_min, rounds_max)
            if key == "runs_max_rounds_per_advance"
            else (KNOB_BY_KEY[key].lo, KNOB_BY_KEY[key].hi)
        )
        if value < lo or value > hi:
            raise PlatformRuntimeError(f"«{key}» debe estar entre {lo} y {hi}.")
        stored[key] = value

    row = (
        db.query(PlatformRuntimeSettings)
        .filter(PlatformRuntimeSettings.id == PLATFORM_RUNTIME_ROW_ID)
        .first()
    )
    if row is None:
        row = PlatformRuntimeSettings(id=PLATFORM_RUNTIME_ROW_ID, values={})
        db.add(row)
    row.values = stored
    row.updated_at = datetime.utcnow()
    row.updated_by = user_id
    db.flush()
    invalidate_overrides_cache()
    return effective_map(db)
