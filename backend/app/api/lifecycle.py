"""CWP10 · API de ciclo de vida: stage board, gates y firmas."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_page_edit, require_page_view
from app.models.agent import Agent
from app.models.lifecycle import (
    GATE_FIRMADO, GATE_RECHAZADO, RISK_LEVELS, AgentRelease, ReleaseGate,
    ReleaseSignature,
)
from app.models.llm_usage import LlmUsageEvent
from app.models.user import User
from app.services import lifecycle_service as svc
from app.services.lifecycle_service import LifecycleError

router = APIRouter()


class PromoteIn(BaseModel):
    to_stage: str


class SignIn(BaseModel):
    line: str
    comment: str = ""


class RejectIn(BaseModel):
    reason: str = ""


class RiskIn(BaseModel):
    risk_level: str
    justification: str = ""


def _agent(db: Session, slug: str) -> Agent:
    a = db.query(Agent).filter(Agent.slug == slug).first()
    if not a:
        raise HTTPException(404, "Agente no encontrado")
    return a


def _agent_by_id(db: Session, agent_id: str) -> Agent:
    a = db.get(Agent, agent_id)
    if not a:
        raise HTTPException(404, "Agente no encontrado")
    return a


def _gate(db: Session, gate_id: str) -> ReleaseGate:
    g = db.get(ReleaseGate, gate_id)
    if not g:
        raise HTTPException(404, "Gate no encontrado")
    return g


def _err(e: LifecycleError) -> HTTPException:
    return HTTPException(422, str(e))


def _month_usage(db: Session) -> dict[str, dict]:
    since = datetime.utcnow() - timedelta(days=30)
    rows = (
        db.query(
            LlmUsageEvent.agent_id,
            func.sum(LlmUsageEvent.total_tokens),
            func.sum(LlmUsageEvent.estimated_cost),
        )
        .filter(LlmUsageEvent.created_at >= since)
        .group_by(LlmUsageEvent.agent_id)
        .all()
    )
    return {str(a): {"tokens": int(t or 0), "eur": round(float(c or 0), 2)} for a, t, c in rows}


@router.get("/board")
def stage_board(db: Session = Depends(get_db), user: User = Depends(require_page_view("ciclo-vida"))):
    """Stage board: tarjetas por etapa con riesgo, gate y coste del mes."""
    agents = db.query(Agent).filter(Agent.status != "archivado" or True).all()
    return svc.board(db, agents, _month_usage(db))


@router.get("/agents/{slug}")
def agent_lifecycle(slug: str, db: Session = Depends(get_db),
                    user: User = Depends(require_page_view("ciclo-vida"))):
    a = _agent(db, slug)
    lc = svc.ensure_lifecycle(db, a)
    db.commit()  # persiste el lifecycle si se acaba de crear
    gate = svc.open_gate(db, str(a.id))
    rel = svc.active_release(db, str(a.id))
    sigs = []
    if gate:
        sigs = [
            {"line": s.line, "action": s.action, "user": s.user_name,
             "comment": s.comment, "at": s.created_at.isoformat() if s.created_at else None}
            for s in db.query(ReleaseSignature).filter(ReleaseSignature.gate_id == gate.id).all()
        ]
    return {
        "agent": {"id": str(a.id), "slug": a.slug, "name": a.name},
        "stage": lc.stage, "risk_level": lc.risk_level,
        "risk_score": lc.risk_score, "blocked": lc.blocked,
        "release": None if not rel else {
            "id": str(rel.id), "version": rel.version,
            "instructions_hash": rel.instructions_hash,
        },
        "gate": None if not gate else {
            "id": str(gate.id), "state": gate.state,
            "from_stage": gate.from_stage, "to_stage": gate.to_stage,
            "prerequisites": gate.prerequisites,
            "required_lines": gate.required_lines,
            "signatures": sigs,
        },
    }


@router.patch("/agents/{slug}/risk")
def set_risk(slug: str, data: RiskIn, db: Session = Depends(get_db),
             user: User = Depends(require_page_edit("ciclo-vida"))):
    """Declara el riesgo del agente (lo confirma un humano, no el clasificador)."""
    if data.risk_level not in RISK_LEVELS:
        raise HTTPException(422, f"risk_level inválido: {data.risk_level}")
    a = _agent(db, slug)
    lc = svc.ensure_lifecycle(db, a)
    lc.risk_level = data.risk_level
    lc.risk_justification = data.justification or lc.risk_justification
    db.commit()
    return {"ok": True, "risk_level": lc.risk_level}


@router.post("/agents/{slug}/promote", status_code=201)
def promote(slug: str, data: PromoteIn, db: Session = Depends(get_db),
            user: User = Depends(require_page_edit("ciclo-vida"))):
    a = _agent(db, slug)
    try:
        gate = svc.promote(db, a, data.to_stage, user)
    except LifecycleError as e:
        raise _err(e)
    db.commit()
    if gate is None:  # empresa con gates en opt-out: avance directo
        return {"gate_id": None, "state": "opt-out", "to_stage": data.to_stage,
                "prerequisites": [], "required_lines": []}
    return {
        "gate_id": str(gate.id), "state": gate.state,
        "to_stage": gate.to_stage,
        "prerequisites": gate.prerequisites,
        "required_lines": gate.required_lines,
    }


@router.post("/gates/{gate_id}/sign")
def sign_gate(gate_id: str, data: SignIn, db: Session = Depends(get_db),
              user: User = Depends(require_page_edit("ciclo-vida"))):
    gate = _gate(db, gate_id)
    try:
        svc.sign(db, gate, user, data.line, data.comment)
    except LifecycleError as e:
        raise _err(e)
    db.commit()
    return {"ok": True, "state": gate.state}


@router.post("/gates/{gate_id}/recheck")
def recheck_gate(gate_id: str, db: Session = Depends(get_db),
                 user: User = Depends(require_page_edit("ciclo-vida"))):
    """Reevalúa los prerrequisitos del gate (p. ej. tras asignar el owner)."""
    gate = _gate(db, gate_id)
    if gate.state in (GATE_FIRMADO, GATE_RECHAZADO):
        raise HTTPException(422, f"gate ya {gate.state}")
    agent = _agent_by_id(db, gate.agent_id)
    lc = svc.ensure_lifecycle(db, agent)
    gate.prerequisites = svc.evaluate_prerequisites(db, agent, lc, gate.to_stage)
    gate.state = svc.GATE_PENDIENTE if any(not p["ok"] for p in gate.prerequisites) else svc.GATE_CUMPLIDO
    db.commit()
    return {"ok": True, "state": gate.state, "prerequisites": gate.prerequisites}


@router.post("/gates/{gate_id}/reject")
def reject_gate(gate_id: str, data: RejectIn, db: Session = Depends(get_db),
                user: User = Depends(require_page_edit("ciclo-vida"))):
    gate = _gate(db, gate_id)
    try:
        svc.reject(db, gate, user, data.reason)
    except LifecycleError as e:
        raise _err(e)
    db.commit()
    return {"ok": True, "state": gate.state}


@router.get("/agents/{slug}/releases")
def releases(slug: str, db: Session = Depends(get_db),
             user: User = Depends(require_page_view("ciclo-vida"))):
    a = _agent(db, slug)
    rels = (
        db.query(AgentRelease)
        .filter(AgentRelease.agent_id == str(a.id))
        .order_by(AgentRelease.created_at.desc())
        .all()
    )
    gates = (
        db.query(ReleaseGate)
        .filter(ReleaseGate.agent_id == str(a.id))
        .order_by(ReleaseGate.created_at.desc())
        .all()
    )
    sig_count = {
        g.id: db.query(ReleaseSignature).filter(
            ReleaseSignature.gate_id == g.id, ReleaseSignature.action == "firmado").count()
        for g in gates
    }
    return [
        {
            "id": str(r.id), "version": r.version, "status": r.status,
            "instructions_hash": r.instructions_hash[:12],
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "gates": [
                {"id": str(g.id), "to_stage": g.to_stage, "state": g.state,
                 "signatures": sig_count.get(g.id, 0), "required": len(g.required_lines)}
                for g in gates if str(g.release_id) == str(r.id)
            ],
        }
        for r in rels
    ]
