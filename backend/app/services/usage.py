"""RF-COST: tokens + € por interacción y por mes, por ámbito de perfil."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (PROFILE_ADMIN, PROFILE_KEYUSER, Agent, LlmUsageEvent,
                        User)


def record_usage(db: Session, *, tenant, agent_id=None, user_id=None,
                 surface="chat", deployment=None, prompt=0, completion=0,
                 price_in=0.0, price_out=0.0) -> LlmUsageEvent:
    """price_* en USD/1M tokens; cost_eur materializado con tipo fijo de empresa."""
    total = prompt + completion
    usd = prompt * price_in / 1e6 + completion * price_out / 1e6
    ev = LlmUsageEvent(
        tenant_id=tenant.id, agent_id=agent_id, user_id=user_id, surface=surface,
        deployment=deployment, prompt_tokens=prompt, completion_tokens=completion,
        total_tokens=total, cost_eur=round(usd * float(tenant.usd_eur_rate), 6))
    db.add(ev)
    return ev


def month_usage(db: Session, tenant_id: str, *, user: User | None = None,
                agent_ids: list[str] | None = None) -> dict:
    """Acumulado del mes natural por ámbito."""
    first = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    q = db.query(
        func.coalesce(func.sum(LlmUsageEvent.total_tokens), 0),
        func.coalesce(func.sum(LlmUsageEvent.cost_eur), 0),
    ).filter(LlmUsageEvent.tenant_id == tenant_id, LlmUsageEvent.created_at >= first)
    if agent_ids is not None:
        q = q.filter(LlmUsageEvent.agent_id.in_(agent_ids))
    elif user is not None and user.profile != PROFILE_ADMIN:
        q = q.filter(LlmUsageEvent.user_id == user.id)
    tokens, eur = q.one()
    return {"tokens": int(tokens), "eur": float(eur), "month": first.strftime("%Y-%m")}


def scoped_agent_ids(db: Session, user: User) -> list[str] | None:
    """Ámbito por perfil: user→propios+delegados; keyuser→subárbol; admin→None (todo)."""
    if user.profile == PROFILE_ADMIN:
        return None
    if user.profile == PROFILE_KEYUSER:
        team = {user.id} | {u.id for u in db.query(User).filter_by(manager_id=user.id)}
        rows = db.query(Agent.id).filter(Agent.owner_user_id.in_(team)).all()
        return [r[0] for r in rows]
    from app.models import AgentDelegation
    own = {r[0] for r in db.query(Agent.id).filter(Agent.owner_user_id == user.id)}
    delegated = {r[0] for r in db.query(AgentDelegation.agent_id)
                 .filter_by(user_id=user.id)}
    return list(own | delegated)
