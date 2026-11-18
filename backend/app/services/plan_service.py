"""Planes comerciales, límites por empresa y resumen de uso."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.tenancy import current_tenant_id
from app.models.tenant import Plan, Tenant, TenantMembership

# Planes de partida (el operador los edita en la consola; precios en céntimos/mes, sin IVA).
DEFAULT_PLANS: tuple[dict[str, Any], ...] = (
    {"code": "basico", "name": "Básico", "price_month_cents": 4900, "max_users": 3, "max_agents": 5,
     "monthly_tokens": 2_000_000, "allowed_models": ["local:*", "gemini:*flash-lite*", "qwen:*flash*"], "sort_order": 1,
     "description": "Para despachos pequeños. IA en servidor propio."},
    {"code": "profesional", "name": "Profesional", "price_month_cents": 14900, "max_users": 10, "max_agents": 20,
     "monthly_tokens": 10_000_000, "allowed_models": ["local:*", "openai:*mini*", "gemini:*flash*", "qwen:*flash*", "qwen:*plus*"],
     "sort_order": 2, "description": "Equipos medianos. IA local y modelos de red económicos."},
    {"code": "empresa", "name": "Empresa", "price_month_cents": 39900, "max_users": None, "max_agents": None,
     "monthly_tokens": 50_000_000, "allowed_models": ["*"], "sort_order": 3,
     "description": "Sin límite de usuarios ni agentes. Todos los modelos."},
)


class LimitExceeded(ValueError):
    pass


def ensure_default_plans(db: Session) -> int:
    n = 0
    for spec in DEFAULT_PLANS:
        if db.query(Plan).filter(Plan.code == spec["code"]).first():
            continue
        db.add(Plan(currency="EUR", trial_days=14, features={}, is_public=True, active=True, **spec))
        n += 1
    if n:
        db.commit()
    return n


def public_plans(db: Session) -> list[Plan]:
    return db.query(Plan).filter(Plan.active.is_(True), Plan.is_public.is_(True)).order_by(Plan.sort_order).all()


def plan_out(p: Plan) -> dict[str, Any]:
    return {
        "id": str(p.id), "code": p.code, "name": p.name, "description": p.description,
        "price_month_cents": p.price_month_cents, "currency": p.currency, "trial_days": p.trial_days,
        "max_users": p.max_users, "max_agents": p.max_agents, "monthly_tokens": p.monthly_tokens,
        "allowed_models": list(p.allowed_models or []), "features": dict(p.features or {}),
        "is_public": p.is_public, "active": p.active, "sort_order": p.sort_order,
        "stripe_price_id": p.stripe_price_id,
    }


def current_tenant(db: Session) -> Optional[Tenant]:
    tid = current_tenant_id()
    return db.get(Tenant, tid) if tid else None


def current_plan(db: Session) -> Optional[Plan]:
    t = current_tenant(db)
    return db.get(Plan, t.plan_id) if t is not None and t.plan_id else None


def count_members(db: Session, tenant_id: str) -> int:
    return (
        db.query(TenantMembership)
        .filter(TenantMembership.tenant_id == tenant_id, TenantMembership.is_active.is_(True))
        .count()
    )


def count_agents(db: Session) -> int:
    from app.models.agent import Agent

    return db.query(Agent).count()


def check_can_add_user(db: Session) -> None:
    t, plan = current_tenant(db), current_plan(db)
    if t is None or plan is None or plan.max_users is None:
        return
    if count_members(db, str(t.id)) >= plan.max_users:
        raise LimitExceeded(f"Tu plan {plan.name} permite {plan.max_users} usuarios. Amplía el plan para añadir más.")


def check_can_add_agent(db: Session) -> None:
    plan = current_plan(db)
    if plan is None or plan.max_agents is None:
        return
    if count_agents(db) >= plan.max_agents:
        raise LimitExceeded(f"Tu plan {plan.name} permite {plan.max_agents} agentes. Amplía el plan para añadir más.")


def usage_summary(db: Session) -> dict[str, Any]:
    from app.services.llm.llm_router import month_tokens

    t, plan = current_tenant(db), current_plan(db)
    if t is None:
        return {}
    return {
        "usuarios": count_members(db, str(t.id)),
        "max_usuarios": plan.max_users if plan else None,
        "agentes": count_agents(db),
        "max_agentes": plan.max_agents if plan else None,
        "tokens_mes": month_tokens(db, str(t.id)),
        "max_tokens_mes": plan.monthly_tokens if plan else None,
        "mes": datetime.utcnow().strftime("%Y-%m"),
    }
