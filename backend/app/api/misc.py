"""Uso (tokens+€), configuración de empresa, auditoría, insight stub (RF-ML)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.core.security import current_user, hash_password, require_admin
from app.db import get_db
from app.models import PROFILES, AuditEvent, Tenant, User
from app.services.usage import month_usage, scoped_agent_ids

router = APIRouter(prefix="/api", tags=["misc"])


class UserIn(BaseModel):
    email: EmailStr
    name: str
    password: str
    profile: str = "user"
    manager_id: str | None = None


@router.post("/users")
def create_user(data: UserIn, admin: User = Depends(require_admin),
                db: Session = Depends(get_db)):
    """Admin crea usuarios (RF-PERF: solo él gestiona accesos)."""
    if data.profile not in PROFILES:
        raise HTTPException(400, f"Perfil inválido: {data.profile}")
    if db.query(User).filter_by(tenant_id=admin.tenant_id, email=data.email).first():
        raise HTTPException(409, "Email ya existe")
    u = User(tenant_id=admin.tenant_id, email=data.email, name=data.name,
             password_hash=hash_password(data.password), profile=data.profile,
             manager_id=data.manager_id)
    db.add(u)
    db.commit()
    return {"id": u.id, "email": u.email, "profile": u.profile}


@router.get("/users")
def list_users(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(User).filter_by(tenant_id=user.tenant_id).all()
    return [{"id": u.id, "email": u.email, "name": u.name, "profile": u.profile,
             "manager_id": u.manager_id} for u in rows]


@router.get("/usage/me")
def my_usage(period: str = "month", user: User = Depends(current_user),
             db: Session = Depends(get_db)):
    """Tokens + € del usuario/agente en el mes natural (RF-COST)."""
    ids = scoped_agent_ids(db, user)
    return month_usage(db, user.tenant_id, agent_ids=ids)


@router.get("/usage/agent/{agent_id}")
def agent_usage(agent_id: str, user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    return month_usage(db, user.tenant_id, agent_ids=[agent_id])


class TenantConfigIn(BaseModel):
    gates_enabled: bool | None = None
    user_can_create_agents: bool | None = None
    usd_eur_rate: float | None = None
    risk_score_threshold: float | None = None
    evidence_retention_days: int | None = None
    gate_escalation_days: int | None = None


@router.get("/config/tenant")
def get_tenant_config(user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = db.get(Tenant, user.tenant_id)
    return {"slug": t.slug, "name": t.name, "gates_enabled": t.gates_enabled,
            "user_can_create_agents": t.user_can_create_agents,
            "usd_eur_rate": float(t.usd_eur_rate),
            "risk_score_threshold": t.risk_score_threshold,
            "evidence_retention_days": t.evidence_retention_days,
            "gate_escalation_days": t.gate_escalation_days}


@router.put("/config/tenant")
def put_tenant_config(data: TenantConfigIn, user: User = Depends(require_admin),
                      db: Session = Depends(get_db)):
    t = db.get(Tenant, user.tenant_id)
    if data.evidence_retention_days is not None and not (30 <= data.evidence_retention_days <= 2557):
        raise HTTPException(400, "Retención: mínimo 1 mes, máximo 7 años")
    for k, v in data.model_dump(exclude_none=True).items():
        setattr(t, k, v)
    db.commit()
    return get_tenant_config(user, db)


@router.get("/audit")
def list_audit(user: User = Depends(current_user), db: Session = Depends(get_db),
               limit: int = 100):
    rows = (db.query(AuditEvent).filter_by(tenant_id=user.tenant_id)
            .order_by(AuditEvent.created_at.desc()).limit(limit))
    return [{"id": r.id, "actor": r.actor_label, "action": r.action,
             "result": r.result, "at": r.created_at.isoformat(),
             "correlation_id": r.correlation_id} for r in rows]


@router.get("/insight/{agent_id}")
def insight(agent_id: str, user: User = Depends(current_user),
            db: Session = Depends(get_db)):
    """RF-ML stub: el job del worker materializará aquí forecast/anomalías/risk."""
    return {"agent_id": agent_id, "forecast_quota": None, "anomalies": [],
            "risk_suggestion": None,
            "status": "pendiente: job FLAML materializa predicciones aquí"}
