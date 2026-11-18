"""API interna de gobernanza — solo agentes vía MCP (token X-CWP-Internal).

mcp-insight proxia aquí; los datos los materializa el worker
(governance_service.materialize_insights) — este endpoint solo lee.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.internal_auth import check_internal as _check_token
from app.core.tenancy import tenant_scope
from app.models.governance import InsightSnapshot
from app.models.agent import Agent

internal = APIRouter()


def _check(token: Optional[str]) -> None:
    _check_token(token)


def _tenant_id(db: Session, tenant: str) -> str:
    row = db.execute(
        text("SELECT id FROM tenants WHERE slug = :t OR id::text = :t"), {"t": tenant}
    ).first()
    if not row:
        raise HTTPException(404, f"Empresa «{tenant}» no encontrada")
    return str(row[0])


@internal.get("/insight")
def insight(
    token: Optional[str] = Depends(_check_token),
    tenant: str = Query(...),
    agent: str = Query(...),
    kind: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Insights materializados de un agente (quota_forecast, cost_forecast,
    risk_trend, anomaly). `kind` filtra una sola métrica."""
    tid = _tenant_id(db, tenant)
    with tenant_scope(tid):
        a = db.query(Agent).filter(Agent.slug == agent).first()
        if not a:
            raise HTTPException(404, f"Agente «{agent}» no encontrado")
        q = db.query(InsightSnapshot).filter(InsightSnapshot.agent_id == str(a.id))
        if kind:
            q = q.filter(InsightSnapshot.kind == kind)
        snaps = q.all()
        return {
            "agent": agent,
            "insights": {
                s.kind: {
                    "computed_at": s.computed_at.isoformat() if s.computed_at else None,
                    **(s.payload or {}),
                }
                for s in snaps
            },
        }
