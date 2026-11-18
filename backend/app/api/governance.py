"""CWP10 · API de gobernanza: config por empresa, evals, insights,
grafo de dependencias, re-gate por riesgo y consumo por ámbito."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_page_edit, require_page_view
from app.core.tenancy import current_tenant_id
from app.models.agent import Agent
from app.models.governance import EvalCase, EvalDataset, EvalRun, InsightSnapshot
from app.models.llm_usage import LlmUsageEvent
from app.models.user import User
from app.services import governance_service as gsvc
from app.services import lifecycle_service as lsvc

router = APIRouter()


class GovernanceIn(BaseModel):
    gates_enabled: Optional[bool] = None
    eur_per_usd: Optional[float] = None
    risk_threshold: Optional[float] = None
    evidence_retention_days: Optional[int] = None
    allow_user_agent_creation: Optional[bool] = None
    otel_enabled: Optional[bool] = None


class DatasetIn(BaseModel):
    name: str
    agent_slug: Optional[str] = None
    description: Optional[str] = None
    threshold: float = 0.8
    judge: str = "substring"


class CaseIn(BaseModel):
    input: str
    expected: str
    weight: float = 1.0


def _tenant(db: Session) -> str:
    tid = current_tenant_id()
    if not tid:
        raise HTTPException(400, "Sin empresa seleccionada")
    return tid


def _agent_by_slug(db: Session, slug: str) -> Agent:
    a = db.query(Agent).filter(Agent.slug == slug).first()
    if not a:
        raise HTTPException(404, "Agente no encontrado")
    return a


# ── config por empresa ──

@router.get("/config")
def get_config(db: Session = Depends(get_db), user: User = Depends(require_page_view("config"))):
    return gsvc.governance_out(gsvc.get_governance(db, _tenant(db)))


@router.put("/config")
def put_config(data: GovernanceIn, db: Session = Depends(get_db),
               user: User = Depends(require_page_edit("config"))):
    gov = gsvc.update_governance(db, _tenant(db), data.model_dump(exclude_none=True))
    db.commit()
    return gsvc.governance_out(gov)


# ── evaluaciones (G3/G13) ──

@router.get("/evals")
def list_datasets(db: Session = Depends(get_db),
                  user: User = Depends(require_page_view("ciclo-vida"))):
    out = []
    for d in db.query(EvalDataset).all():
        last = (db.query(EvalRun).filter(EvalRun.dataset_id == str(d.id))
                .order_by(EvalRun.created_at.desc()).first())
        cases = db.query(func.count(EvalCase.id)).filter(EvalCase.dataset_id == str(d.id)).scalar()
        out.append({
            "id": str(d.id), "name": d.name,
            "agent_slug": db.get(Agent, d.agent_id).slug if d.agent_id and db.get(Agent, d.agent_id) else None,
            "enabled": d.enabled, "cases": cases,
            "policy": d.policy,
            "last_run": None if not last else {
                "id": str(last.id), "score": last.score, "passed": last.passed,
                "at": last.created_at.isoformat() if last.created_at else None,
            },
        })
    return out


@router.post("/evals", status_code=201)
def create_dataset(data: DatasetIn, db: Session = Depends(get_db),
                   user: User = Depends(require_page_edit("ciclo-vida"))):
    agent = _agent_by_slug(db, data.agent_slug) if data.agent_slug else None
    d = EvalDataset(name=data.name, description=data.description,
                    agent_id=str(agent.id) if agent else None,
                    policy={"threshold": data.threshold, "judge": data.judge})
    db.add(d)
    db.commit()
    return {"id": str(d.id), "name": d.name}


@router.post("/evals/{dataset_id}/cases", status_code=201)
def add_case(dataset_id: str, data: CaseIn, db: Session = Depends(get_db),
             user: User = Depends(require_page_edit("ciclo-vida"))):
    if not db.get(EvalDataset, dataset_id):
        raise HTTPException(404, "Dataset no encontrado")
    c = EvalCase(dataset_id=dataset_id, input=data.input,
                 expected=data.expected, weight=data.weight)
    db.add(c)
    db.commit()
    return {"id": str(c.id)}


@router.post("/evals/{dataset_id}/run", status_code=201)
def run_eval(dataset_id: str, db: Session = Depends(get_db),
             user: User = Depends(require_page_edit("ciclo-vida"))):
    d = db.get(EvalDataset, dataset_id)
    if not d:
        raise HTTPException(404, "Dataset no encontrado")
    rel = lsvc.active_release(db, str(d.agent_id)) if d.agent_id else None
    run = gsvc.run_eval_dataset(db, d, release_id=str(rel.id) if rel else None)
    db.commit()
    return {"id": str(run.id), "score": run.score, "passed": run.passed,
            "passed_cases": run.passed_cases, "total": run.total, "results": run.results}


@router.get("/evals/{dataset_id}/cases")
def list_cases(dataset_id: str, db: Session = Depends(get_db),
               user: User = Depends(require_page_view("ciclo-vida"))):
    return [{"id": str(c.id), "input": c.input, "expected": c.expected, "weight": c.weight}
            for c in db.query(EvalCase).filter(EvalCase.dataset_id == dataset_id).all()]


@router.get("/evals/{dataset_id}/runs")
def list_runs(dataset_id: str, db: Session = Depends(get_db),
              user: User = Depends(require_page_view("ciclo-vida"))):
    return [{"id": str(r.id), "score": r.score, "passed": r.passed,
             "passed_cases": r.passed_cases, "total": r.total,
             "release_id": str(r.release_id) if r.release_id else None,
             "at": r.created_at.isoformat() if r.created_at else None}
            for r in db.query(EvalRun).filter(EvalRun.dataset_id == dataset_id)
            .order_by(EvalRun.created_at.desc()).limit(20).all()]


# ── insights (G7) ──

@router.get("/insight/{slug}")
def insight(slug: str, db: Session = Depends(get_db),
            user: User = Depends(require_page_view("dashboard"))):
    a = _agent_by_slug(db, slug)
    return gsvc.get_insights(db, str(a.id))


# ── grafo de dependencias (G12) ──

@router.get("/dependencies")
def dependencies(db: Session = Depends(get_db),
                 user: User = Depends(require_page_view("ciclo-vida"))):
    return gsvc.dependency_graph(db)


# ── re-gate por riesgo (G9) ──

@router.post("/agents/{slug}/re-gate")
def re_gate(slug: str, db: Session = Depends(get_db),
            user: User = Depends(require_page_edit("ciclo-vida"))):
    """Desbloquea la release congelada por risk_score tras un re-gate firmado.
    Requiere un gate firmado hacia la etapa actual abierto tras el bloqueo."""
    a = _agent_by_slug(db, slug)
    if gsvc.request_regate(db, str(a.id)):
        db.commit()
        return {"ok": True, "blocked": False}
    raise HTTPException(422, "Sin bloqueo activo o falta un re-gate firmado")


# ── consumo por ámbito (G10/G17) ──

def _usage_query(db: Session, since, user_ids=None, agent_ids=None):
    q = db.query(
        func.sum(LlmUsageEvent.total_tokens),
        func.sum(LlmUsageEvent.estimated_cost),
        func.sum(LlmUsageEvent.cost_eur),
        func.count(LlmUsageEvent.id),
    ).filter(LlmUsageEvent.created_at >= since)
    if user_ids is not None:
        q = q.filter(LlmUsageEvent.user_id.in_([str(u) for u in user_ids]))
    if agent_ids is not None:
        q = q.filter(LlmUsageEvent.agent_id.in_([str(a) for a in agent_ids]))
    t, usd, eur, calls = q.first()
    return {"tokens": int(t or 0), "usd": round(float(usd or 0), 4),
            "eur": round(float(eur or 0), 4), "calls": int(calls or 0)}


@router.get("/usage/me")
def usage_me(days: int = 30, db: Session = Depends(get_db),
             user: User = Depends(require_page_view("inbox"))):
    """Solo MI consumo (perfil usuario)."""
    return _usage_query(db, datetime.utcnow() - timedelta(days=days), user_ids=[user.id])


@router.get("/usage/team")
def usage_team(days: int = 30, db: Session = Depends(get_db),
               user: User = Depends(require_page_view("dashboard"))):
    """Consumo de mi subárbol: yo + subordinados (perfil key user)."""
    sub_ids = [str(u.id) for u in db.query(User).filter(User.manager_id == str(user.id)).all()]
    return {"scope": "team", "members": len(sub_ids) + 1,
            **_usage_query(db, datetime.utcnow() - timedelta(days=days),
                           user_ids=[user.id, *sub_ids])}


@router.get("/usage/company")
def usage_company(days: int = 30, db: Session = Depends(get_db),
                  user: User = Depends(require_page_view("dashboard"))):
    """Consumo de la empresa (admin)."""
    return {"scope": "company",
            **_usage_query(db, datetime.utcnow() - timedelta(days=days))}


@router.get("/team")
def team(db: Session = Depends(get_db),
         user: User = Depends(require_page_view("dashboard"))):
    """Subordinados directos del key user (jerarquía manager_id, G17)."""
    subs = db.query(User).filter(User.manager_id == str(user.id)).all()
    return [{"id": str(u.id), "email": u.email,
             "name": getattr(u, "display_name", None) or u.email}
            for u in subs]


@router.get("/usage/agents")
def usage_agents(days: int = 30, db: Session = Depends(get_db),
                 user: User = Depends(require_page_view("dashboard"))):
    """Consumo por agente de los últimos `days` días (tokens + €)."""
    since = datetime.utcnow() - timedelta(days=days)
    rows = db.query(
        LlmUsageEvent.agent_id,
        func.sum(LlmUsageEvent.total_tokens),
        func.sum(LlmUsageEvent.cost_eur),
    ).filter(LlmUsageEvent.created_at >= since,
             LlmUsageEvent.agent_id.isnot(None)).group_by(LlmUsageEvent.agent_id).all()
    agents = {str(a.id): a for a in db.query(Agent).all()}
    return sorted([
        {"agent_id": str(aid), "slug": agents.get(str(aid)).slug if agents.get(str(aid)) else None,
         "name": agents.get(str(aid)).name if agents.get(str(aid)) else None,
         "tokens": int(t or 0), "eur": round(float(c or 0), 4)}
        for aid, t, c in rows], key=lambda x: -x["eur"])
