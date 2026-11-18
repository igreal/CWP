"""Gobierno: stage board, gates, firmas (RF-LIFE + RF-UI-BOARD)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.security import current_user
from app.db import get_db
from app.models import (STAGES, Agent, ReleaseGate, Tenant, User)
from app.services.lifecycle import promote, sign_gate
from app.services.usage import month_usage

router = APIRouter(prefix="/api", tags=["governance"])


@router.get("/stage-board")
def stage_board(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Kanban por etapa: tarjetas con badges (firmas pendientes, prereqs rojos,
    riesgo, bloqueo, coste del mes)."""
    agents = db.query(Agent).filter(Agent.tenant_id == user.tenant_id).all()
    month = month_usage(db, user.tenant_id)
    pending = {g.agent_id: g for g in db.query(ReleaseGate)
               .join(Agent, Agent.id == ReleaseGate.agent_id)
               .filter(Agent.tenant_id == user.tenant_id,
                       ReleaseGate.state.in_(["pendiente", "cumplido"]))}
    cards = {}
    for stage in STAGES:
        cards[stage] = []
    for a in agents:
        g = pending.get(a.id)
        cards[a.stage].append({
            "id": a.id, "name": a.name, "slug": a.slug,
            "risk_level": a.risk_level, "risk_score": a.risk_score,
            "blocked": a.blocked,
            "gate": {"id": g.id, "state": g.state,
                     "red": [p for p in g.prereqs if p.get("ok") is False],
                     "required_lines": g.required_lines} if g else None,
            "month_tokens": month["tokens"], "month_eur": month["eur"],
        })
    return {"stages": list(STAGES), "cards": cards,
            "requirements": STAGE_REQUIREMENTS}


STAGE_REQUIREMENTS = {
    "definicion": ["caso de uso identificado", "owner asignado"],
    "analisis": ["clasificación de riesgo sugerida", "ficha completa"],
    "diseno": ["misión y reglas", "skills y conocimiento", "grants MCP"],
    "pruebas": ["ficha completa", "riesgo justificado", "suite de evaluación"],
    "despliegue": ["eval superada", "harness sin críticos", "firmas de líneas"],
    "retirado": ["accesos revocados", "runs cerrados", "evidencia archivada"],
}


class PromoteIn(BaseModel):
    to_stage: str


class SignIn(BaseModel):
    line: str = "negocio"
    verdict: str  # ok | no_ok
    comment: str


def _agent_or_404(db: Session, user: User, agent_id: str) -> Agent:
    a = db.get(Agent, agent_id)
    if not a or a.tenant_id != user.tenant_id:
        raise HTTPException(404, "Agente no encontrado")
    return a


@router.post("/agents/{agent_id}/promote")
def do_promote(agent_id: str, data: PromoteIn, user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    agent = _agent_or_404(db, user, agent_id)
    tenant = db.get(Tenant, user.tenant_id)
    gate = promote(db, agent, data.to_stage, user, tenant)
    db.commit()
    if gate is None:
        return {"moved": True, "stage": agent.stage}
    return {"gate_id": gate.id, "state": gate.state,
            "prereqs": gate.prereqs, "required_lines": gate.required_lines}


@router.get("/gates")
def list_gates(user: User = Depends(current_user), db: Session = Depends(get_db),
               state: str | None = None):
    q = (db.query(ReleaseGate).join(Agent, Agent.id == ReleaseGate.agent_id)
         .filter(Agent.tenant_id == user.tenant_id))
    if state:
        q = q.filter(ReleaseGate.state == state)
    return [{"id": g.id, "agent_id": g.agent_id, "from": g.from_stage,
             "to": g.to_stage, "state": g.state, "prereqs": g.prereqs,
             "required_lines": g.required_lines,
             "signatures": [{"line": s.line, "verdict": s.verdict,
                             "user_id": s.user_id} for s in g.signatures]}
            for g in q.order_by(ReleaseGate.created_at.desc())]


@router.post("/gates/{gate_id}/sign")
def do_sign(gate_id: str, data: SignIn, request: Request,
            user: User = Depends(current_user), db: Session = Depends(get_db)):
    gate = db.get(ReleaseGate, gate_id)
    if not gate:
        raise HTTPException(404, "Gate no encontrado")
    agent = _agent_or_404(db, user, gate.agent_id)
    tenant = db.get(Tenant, user.tenant_id)
    sign_gate(db, gate, user, data.line, data.verdict, data.comment,
              request.client.host if request.client else None, tenant)
    db.commit()
    return {"state": gate.state, "agent_stage": agent.stage}
