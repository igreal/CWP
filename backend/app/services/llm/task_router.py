"""Selección del modelo más eficiente por tipo de tarea (reglas + telemetría).

``select_model_for_task`` elige la referencia «proveedor:modelo» para cada uso:
reglas por tipo de tarea (chat → rápido/barato, generación → calidad…) más el
reordenado con lo medido en ``llm_usage_events`` (latencia, coste y éxito reales).

Fuentes de candidatos, por orden:
  1. Suscripciones de IA de la empresa (``tenant_llm_subscriptions`` activas);
  2. Modelos de plataforma permitidos por el plan (``models_for_tenant``).
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.services.llm.llm_router import (
    ResolvedModel, models_for_tenant, resolve, split_ref, tenant_default_ref,
)

logger = get_logger(__name__)

# Familia preferida por tarea: nombre del modelo debe contener uno de estos patrones
# (de preferido a menos preferido). «lite/mini/small/flash» → rápido y barato.
TASK_RULES: dict[str, list[str]] = {
    "chat":        ["flash-lite", "mini", "small", "flash", "gpt-oss:20b"],
    "extraccion":  ["flash-lite", "mini", "small", "flash"],
    "ciclo":       ["flash", "mini", "plus", "large"],
    "generacion":  ["gpt-4.1", "large", "plus", "pro", "flash"],
    "sintesis":    ["flash", "mini", "plus", "large"],
}
_TASK_KINDS = set(TASK_RULES)


def tenant_subscriptions(db: Session) -> list[Any]:
    """Suscripciones de IA activas de la empresa actual (más prioritarias primero)."""
    from app.models.tenant import TenantLlmSubscription

    return (
        db.query(TenantLlmSubscription)
        .filter(TenantLlmSubscription.is_active.is_(True))
        .order_by(TenantLlmSubscription.priority.desc(), TenantLlmSubscription.created_at)
        .all()
    )


def _telemetry_stats(db: Session, days: int = 30) -> dict[str, dict[str, float]]:
    """Por deployment (proveedor:modelo): latencia media, coste medio y tasa de éxito."""
    from datetime import datetime, timedelta

    from app.models.llm_usage import LlmUsageEvent

    since = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.query(
            LlmUsageEvent.deployment,
            func.count().label("n"),
            func.avg(LlmUsageEvent.latency_ms).label("lat"),
            func.avg(LlmUsageEvent.estimated_cost).label("cost"),
            func.avg(
                (LlmUsageEvent.finish_reason.isnot(None)).cast(
                    __import__("sqlalchemy").Integer
                )
            ).label("ok"),
        )
        .filter(LlmUsageEvent.created_at >= since, LlmUsageEvent.dry_run.is_(False),
                LlmUsageEvent.deployment.isnot(None))
        .group_by(LlmUsageEvent.deployment)
        .all()
    )
    return {
        str(r.deployment): {"n": r.n, "lat": float(r.lat or 0),
                            "cost": float(r.cost or 0), "ok": float(r.ok or 0)}
        for r in rows
    }


def _score_model(ref: str, task: str, stats: dict[str, dict[str, float]],
                 sub_boost: float = 0.0) -> float:
    """Puntuación de un candidato: reglas de familia + telemetría + prioridad de suscripción."""
    _, model = split_ref(ref)
    model = (model or ref).lower()
    prefs = TASK_RULES.get(task, TASK_RULES["ciclo"])
    base = next((100.0 - i * 10 for i, p in enumerate(prefs) if p in model), 40.0)
    t = stats.get(ref)
    if t and t["n"] >= 5:
        # Mejora real: éxito alto y latencia/coste bajos suben el candidato.
        base += t["ok"] * 20.0
        base -= min(t["lat"] / 4000.0, 15.0)
        base -= min(t["cost"] * 1000.0, 15.0)
    return base + sub_boost


def select_model_for_task(db: Session, task: str,
                          requested: Optional[str] = None) -> ResolvedModel:
    """El modelo más eficiente para el tipo de tarea, dentro de lo contratado.

    task: chat | extraccion | ciclo | generacion | sintesis
    """
    if requested:  # elección explícita siempre gana
        return resolve(db, requested)
    if task not in _TASK_KINDS:
        task = "ciclo"

    stats = _telemetry_stats(db)
    subs = tenant_subscriptions(db)
    candidates: list[tuple[str, float]] = []
    for s in subs:
        for m in (s.models or []):
            candidates.append((f"{s.provider}:{m}", 15.0))  # suscripción propia suma

    allowed = models_for_tenant(db)
    candidates += [(m["ref"], 0.0) for m in allowed]
    if not candidates:
        return resolve(db, tenant_default_ref(db))

    best = max(candidates, key=lambda c: _score_model(c[0], task, stats, c[1]))[0]
    try:
        return resolve(db, best)
    except Exception:  # noqa: BLE001 — si la suscripción falla, cae al defecto
        logger.warning("Modelo por tarea no resolvible; al defecto",
                       extra_data={"task": task, "elegido": best})
        return resolve(db, tenant_default_ref(db))


def ping_tenant_subscription(db: Session, sub_id: str) -> Optional[dict[str, Any]]:
    """Ping al proveedor de una suscripción de la empresa con su primer modelo."""
    import time

    from openai import OpenAI

    from app.core.config import settings
    from app.core.crypto import decrypt_str
    from app.models.tenant import TenantLlmSubscription
    from app.services.llm.llm_router import PRESETS, provider_api_key

    s = db.get(TenantLlmSubscription, sub_id)
    if s is None:
        return None
    preset = PRESETS.get(s.provider, {})
    api_key = decrypt_str(s.api_key_enc) if s.api_key_enc else None
    if api_key:
        base_url = (s.base_url or preset.get("base_url") or "").rstrip("/")
    else:  # sin clave propia → plataforma: solo con el base_url del proveedor
        from app.models.tenant import LlmProvider

        prov = db.query(LlmProvider).filter(LlmProvider.slug == s.provider).first()
        api_key = provider_api_key(prov) if prov else None
        base_url = ((prov.base_url if prov else None) or preset.get("base_url") or "").rstrip("/")
    model = (s.models or [None])[0] or ((preset.get("models") or [{}])[0].get("id"))
    if not model:
        return {"ok": False, "error": "Sin modelo configurado en la suscripción"}
    try:
        c = OpenAI(base_url=base_url or None, api_key=api_key or "local",
                   timeout=settings.LLM_REQUEST_TIMEOUT_S)
        t0 = time.monotonic()
        r = c.chat.completions.create(
            model=model, max_tokens=16, temperature=0,
            messages=[{"role": "user", "content": "Responde solo: OK"}],
        )
        return {"ok": True, "model": model, "latencia_ms": int((time.monotonic() - t0) * 1000),
                "reply": (r.choices[0].message.content or "").strip()[:80]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "model": model, "error": str(exc)[:500]}
