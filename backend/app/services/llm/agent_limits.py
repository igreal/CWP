"""Límites de tokens y rondas: settings de plataforma, override por agente.

Se leen de ``checkpoint_config`` (mismo saco que ``max_turns``). Si la clave
falta o no es un entero positivo, gana el default de plataforma.
"""
from __future__ import annotations

import re
from typing import Any

from app.core.config import settings
from app.services.platform_runtime_settings import get_int

LLM_DEPLOYMENT_MAX_LEN = 120
# Azure: «gpt-4.1-mini» · Ollama: «qwen3:30b-a3b», «hf.co/org/modelo:Q4_K_M».
_LLM_DEPLOYMENT_RE = re.compile(r"^[A-Za-z0-9._:/-]{1,120}$")


def _checkpoint(agent: Any | None) -> dict[str, Any]:
    cfg = getattr(agent, "checkpoint_config", None) if agent is not None else None
    return cfg if isinstance(cfg, dict) else {}


def _positive_int(raw: Any, default: int, *, lo: int, hi: int) -> int:
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    if value < lo:
        return default
    return min(value, hi)


def chat_max_tokens(agent: Any | None = None) -> int:
    return _positive_int(
        _checkpoint(agent).get("max_tokens"),
        get_int("chat_llm_max_tokens"),
        lo=16,
        hi=128_000,
    )


def chat_max_tool_rounds(agent: Any | None = None) -> int:
    return _positive_int(
        _checkpoint(agent).get("max_tool_rounds"),
        get_int("chat_llm_max_tool_rounds"),
        lo=1,
        hi=50,
    )


def chat_max_tools_per_round(agent: Any | None = None) -> int:
    return _positive_int(
        _checkpoint(agent).get("max_tools_per_round"),
        get_int("chat_llm_max_tools_per_round"),
        lo=1,
        hi=20,
    )


def normalize_llm_deployment(value: Any) -> str | None:
    """Vacío → plataforma. Nombre inválido → ValueError (alta/edición)."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("El modelo de IA debe ser un nombre de modelo o deployment (texto).")
    name = value.strip()
    if not name:
        return None
    if (
        len(name) > LLM_DEPLOYMENT_MAX_LEN
        or not _LLM_DEPLOYMENT_RE.fullmatch(name)
        or name.startswith("/")
        or ".." in name
    ):
        raise ValueError(
            "El modelo de IA no es un nombre de modelo o deployment válido "
            "(letras, números, punto, dos puntos, barra, guion o guion bajo; máximo 120 caracteres)."
        )
    return name


def resolve_llm_deployment(agent: Any | None = None) -> str:
    """Deployment que usará chat y ciclos: el del agente, o el de plataforma."""
    raw = getattr(agent, "llm_deployment", None) if agent is not None else None
    custom = raw.strip() if isinstance(raw, str) else ""
    if custom:
        return custom
    # Multiempresa: modelo por defecto de la empresa (o de la plataforma)
    try:
        from app.core.database import SessionLocal
        from app.services.llm.llm_router import tenant_default_ref

        db = SessionLocal()
        try:
            ref = tenant_default_ref(db)
        finally:
            db.close()
        if ref:
            return ref
    except Exception:  # noqa: BLE001 — sin BD o sin empresa: configuración clásica
        pass
    return (settings.AZURE_OPENAI_DEPLOYMENT or "").strip()


_LOCAL_MODELS_CACHE: tuple[float, list[str]] | None = None
_LOCAL_MODELS_TTL_S = 60.0


def _local_llm_models() -> list[str]:
    """Modelos disponibles en el servidor local (Ollama: GET /v1/models). Cache 60 s."""
    import time

    global _LOCAL_MODELS_CACHE
    now = time.monotonic()
    if _LOCAL_MODELS_CACHE and now - _LOCAL_MODELS_CACHE[0] < _LOCAL_MODELS_TTL_S:
        return list(_LOCAL_MODELS_CACHE[1])
    models: list[str] = []
    try:
        from openai import OpenAI

        client = OpenAI(
            base_url=settings.LLM_BASE_URL.strip().rstrip("/"),
            api_key=(settings.LLM_API_KEY or "").strip() or "local",
            timeout=3.0,
            max_retries=0,
        )
        models = sorted({m.id for m in client.models.list().data if getattr(m, "id", None)})
    except Exception:  # noqa: BLE001 — el selector no debe romper si Ollama no responde
        models = []
    _LOCAL_MODELS_CACHE = (now, models)
    return list(models)


def known_llm_deployments() -> list[str]:
    """Modelos que puede elegir la empresa (conector de IA) o, sin proveedores, los clásicos."""
    try:
        from app.core.database import SessionLocal
        from app.services.llm.llm_router import models_for_tenant

        db = SessionLocal()
        try:
            refs = [m["ref"] for m in models_for_tenant(db)]
        finally:
            db.close()
        if refs:
            return refs
    except Exception:  # noqa: BLE001
        pass
    return _known_llm_deployments_legacy()


def _known_llm_deployments_legacy() -> list[str]:
    """Sugerencias para el selector.

    Azure: plataforma + deployments con tarifa semilla.
    Local (Ollama/OpenAI-compatible): plataforma + modelos que expone el servidor.
    """
    from app.services.llm.llm_usage_service import DEFAULT_PRICE_ROWS

    seen: list[str] = []
    platform = (settings.AZURE_OPENAI_DEPLOYMENT or "").strip()
    if platform:
        seen.append(platform)
    if not settings.llm_is_azure:
        for name in _local_llm_models():
            if name not in seen:
                seen.append(name)
        return seen
    for row in DEFAULT_PRICE_ROWS:
        name = str(row.get("deployment") or "").strip()
        if name and name not in seen:
            seen.append(name)
    return seen


def run_max_rounds_per_advance(agent: Any | None = None) -> int:
    """Rondas de LLM por avance de ciclo antes de escalar sin tool de control."""
    return _positive_int(
        _checkpoint(agent).get("max_rounds_per_advance"),
        get_int("runs_max_rounds_per_advance"),
        lo=get_int("runs_max_rounds_per_advance_min"),
        hi=get_int("runs_max_rounds_per_advance_max"),
    )
