"""CWP 5.0 · cuotas del runtime 24/7 por empresa.

Todos los agentes de todas las empresas trabajan a la vez, sin depender de que haya alguien
conectado. Para que una empresa no acapare el servidor (NAS de 16 GB):

- **Concurrencia**: máximo de ejecuciones de agentes simultáneas por empresa
  (``tenants.max_concurrent_agents`` o ``CWP_DEFAULT_MAX_CONCURRENT_AGENTS``). Las ranuras
  se reservan al empezar una ejecución en segundo plano y se liberan al terminar.
- **Gasto de IA diario**: ``tenants.daily_llm_budget_cents`` (o ``CWP_DEFAULT_DAILY_LLM_BUDGET_CENTS``;
  0 = sin límite). Al superarlo, los agentes de la empresa se pausan hasta el día siguiente
  (UTC) y se avisa a los administradores. Se reanudan solos.
- **Cola justa**: el ticker recorre los departamentos en orden rotatorio, de modo que ninguno
  se queda siempre el último.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any, Iterator, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.core.tenancy import system_scope

logger = get_logger(__name__)

_lock = threading.Lock()
_active: dict[str, int] = {}
_limits_cache: dict[str, tuple[float, int, int, bool]] = {}
_CACHE_TTL = 20.0


def _default_concurrency() -> int:
    return max(1, int(getattr(settings, "CWP_DEFAULT_MAX_CONCURRENT_AGENTS", 3) or 3))


def _default_budget() -> int:
    return max(0, int(getattr(settings, "CWP_DEFAULT_DAILY_LLM_BUDGET_CENTS", 0) or 0))


def invalidate(tenant_id: Optional[str] = None) -> None:
    if tenant_id:
        _limits_cache.pop(str(tenant_id), None)
    else:
        _limits_cache.clear()


def limits(tenant_id: str) -> tuple[int, int, bool]:
    """(máx. concurrentes, presupuesto diario en céntimos (0 = sin límite), pausada)."""
    import time

    tid = str(tenant_id)
    hit = _limits_cache.get(tid)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL:
        return hit[1], hit[2], hit[3]
    from app.core.database import SessionLocal
    from app.models.tenant import Tenant

    with system_scope():
        db = SessionLocal()
        try:
            t = db.get(Tenant, tid)
            conc = (t.max_concurrent_agents if t and t.max_concurrent_agents else None) or _default_concurrency()
            budget = (t.daily_llm_budget_cents if t and t.daily_llm_budget_cents is not None else None)
            budget = _default_budget() if budget is None else max(0, budget)
            paused = bool(t and t.agents_paused and (t.paused_until is None or t.paused_until > datetime.utcnow()))
        finally:
            db.close()
    _limits_cache[tid] = (time.monotonic(), conc, budget, paused)
    return conc, budget, paused


def active(tenant_id: str) -> int:
    with _lock:
        return _active.get(str(tenant_id), 0)


def has_capacity(tenant_id: str) -> bool:
    conc, _, paused = limits(tenant_id)
    return not paused and active(tenant_id) < conc


def acquire(tenant_id: str) -> bool:
    conc, _, paused = limits(tenant_id)
    if paused:
        return False
    tid = str(tenant_id)
    with _lock:
        if _active.get(tid, 0) >= conc:
            return False
        _active[tid] = _active.get(tid, 0) + 1
        return True


def release(tenant_id: str) -> None:
    tid = str(tenant_id)
    with _lock:
        n = _active.get(tid, 0) - 1
        if n <= 0:
            _active.pop(tid, None)
        else:
            _active[tid] = n


@contextmanager
def slot(tenant_id: str, *, force: bool = False) -> Iterator[bool]:
    """Reserva una ranura de ejecución. ``force`` la toma aunque no quede (acciones humanas)."""
    got = acquire(tenant_id)
    if not got and force:
        tid = str(tenant_id)
        with _lock:
            _active[tid] = _active.get(tid, 0) + 1
        got = True
    try:
        yield got
    finally:
        if got:
            release(tenant_id)


def spend_today_cents(db: Session, tenant_id: str) -> int:
    from app.models.llm_usage import LlmUsageEvent

    start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    with system_scope():
        total = (
            db.query(func.coalesce(func.sum(LlmUsageEvent.estimated_cost), 0))
            .filter(LlmUsageEvent.tenant_id == str(tenant_id), LlmUsageEvent.created_at >= start)
            .scalar()
        )
    try:
        return int(round(float(total or 0) * 100))
    except (TypeError, ValueError):
        return 0


def department_spend_today_cents(db: Session, tenant_id: str, department_id: str) -> int:
    from app.models.llm_usage import LlmUsageEvent

    start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    with system_scope():
        total = (
            db.query(func.coalesce(func.sum(LlmUsageEvent.estimated_cost), 0))
            .filter(
                LlmUsageEvent.tenant_id == str(tenant_id),
                LlmUsageEvent.department_id == str(department_id),
                LlmUsageEvent.created_at >= start,
            )
            .scalar()
        )
    try:
        return int(round(float(total or 0) * 100))
    except (TypeError, ValueError):
        return 0


def _department_budget(db: Session, tenant_id: str, department_id: str) -> int:
    from app.models.department import Department

    with system_scope():
        department = (
            db.query(Department)
            .filter(Department.tenant_id == str(tenant_id), Department.id == str(department_id))
            .first()
        )
    try:
        return max(0, int((department.settings or {}).get("presupuesto_diario_cents") or 0)) if department else 0
    except (TypeError, ValueError):
        return 0


def department_over_budget(db: Session, tenant_id: str, department_id: str) -> Optional[str]:
    budget = _department_budget(db, tenant_id, department_id)
    if not budget:
        return None
    spent = department_spend_today_cents(db, tenant_id, department_id)
    if spent < budget:
        return None
    reason = (
        f"Gasto de IA de hoy ({spent / 100:.2f}) por encima del presupuesto diario "
        f"del departamento ({budget / 100:.2f})"
    )
    today = datetime.utcnow().date().isoformat()
    _notify_admins(
        str(tenant_id),
        reason,
        title="Agentes del departamento en pausa por cuota diaria",
        dedupe_key=f"quota:{department_id}:{today}",
    )
    return reason


def department_status(db: Session, tenant_id: str, department_id: str) -> dict[str, Any]:
    budget = _department_budget(db, tenant_id, department_id)
    spent = department_spend_today_cents(db, tenant_id, department_id)
    return {
        "presupuesto_diario_cents": budget,
        "gasto_hoy_cents": spent,
        "en_pausa": bool(budget and spent >= budget),
    }


def enforce_budget(db: Session, tenant_id: str) -> Optional[str]:
    """Pausa (o reanuda) los agentes de la empresa según el gasto de hoy. Devuelve el motivo si pausa."""
    from app.models.tenant import Tenant

    with system_scope():
        t = db.get(Tenant, str(tenant_id))
        if t is None:
            return None
        now = datetime.utcnow()
        # Reanudación automática de una pausa por cuota vencida
        if t.agents_paused and t.paused_until is not None and t.paused_until <= now:
            t.agents_paused, t.paused_reason, t.paused_until = False, None, None
            db.commit()
            invalidate(tenant_id)
            logger.info("Agentes reanudados tras la pausa por cuota", extra_data={"tenant": t.slug})
        _, budget, _ = limits(tenant_id)
        if not budget or t.agents_paused:
            return None
        spent = spend_today_cents(db, tenant_id)
        if spent < budget:
            return None
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        reason = f"Gasto de IA de hoy ({spent / 100:.2f}) por encima del límite diario ({budget / 100:.2f})"
        t.agents_paused, t.paused_reason, t.paused_until = True, reason[:300], tomorrow
        db.commit()
        invalidate(tenant_id)
        logger.warning("Agentes de la empresa pausados por cuota", extra_data={"tenant": t.slug, "motivo": reason})
        tid = str(t.id)
    _notify_admins(tid, reason)
    return reason


def _notify_admins(
    tenant_id: str,
    reason: str,
    *,
    title: str = "Agentes en pausa por cuota diaria",
    dedupe_key: Optional[str] = None,
) -> None:
    try:
        from app.core.database import SessionLocal
        from app.core.tenancy import tenant_scope
        from app.services import notices as N

        with tenant_scope(tenant_id):
            db = SessionLocal()
            try:
                N.safe_notify(db, kind="problema", title=title, body=reason,
                              agent=None, user_ids=[], routing=["admin"], source="sistema",
                              dedupe_key=dedupe_key or f"quota:{datetime.utcnow().date().isoformat()}")
                db.commit()
            finally:
                db.close()
    except Exception as exc:  # noqa: BLE001 — el aviso no puede frenar la pausa
        logger.warning("No se pudo avisar de la pausa por cuota", extra_data={"error": str(exc)})


def status(db: Session, tenant_id: str) -> dict[str, Any]:
    conc, budget, paused = limits(tenant_id)
    from app.models.tenant import Tenant

    with system_scope():
        t = db.get(Tenant, str(tenant_id))
    return {
        "max_concurrentes": conc,
        "activos": active(tenant_id),
        "presupuesto_diario_cents": budget,
        "gasto_hoy_cents": spend_today_cents(db, tenant_id),
        "pausada": paused,
        "motivo": t.paused_reason if t else None,
        "hasta": t.paused_until.isoformat() if t and t.paused_until else None,
    }


def set_limits(db: Session, tenant_id: str, *, max_concurrent: Optional[int] = None,
               daily_budget_cents: Optional[int] = None, paused: Optional[bool] = None) -> None:
    from app.models.tenant import Tenant

    with system_scope():
        t = db.get(Tenant, str(tenant_id))
        if t is None:
            raise ValueError("Empresa no encontrada")
        if max_concurrent is not None:
            t.max_concurrent_agents = max(1, int(max_concurrent)) if max_concurrent else None
        if daily_budget_cents is not None:
            t.daily_llm_budget_cents = max(0, int(daily_budget_cents))
        if paused is not None:
            t.agents_paused = bool(paused)
            t.paused_reason = "Pausa manual del superadmin" if paused else None
            t.paused_until = None
        db.commit()
    invalidate(tenant_id)


# Orden rotatorio de departamentos (cola justa)
_rr_offset = 0


def fair_order(items: list[Any]) -> list[Any]:
    global _rr_offset
    if not items:
        return items
    k = _rr_offset % len(items)
    _rr_offset += 1
    return items[k:] + items[:k]


def run_in_slot(tenant_id: str, fn, *args, **kwargs):
    """Ejecuta fn ocupando una ranura de la empresa (ya reservada por la cola: force)."""
    with slot(tenant_id, force=True):
        return fn(*args, **kwargs)
