"""Agentes: alta (delegación acotada RF-PERF), ficha, stage board, delegaciones."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.security import current_user, require_admin, require_keyuser
from app.db import get_db
from app.models import (PROFILE_ADMIN, PROFILE_KEYUSER, PROFILE_USER, Agent,
                        AgentDelegation, AgentMcpGrant, MCP_ACCESS, McpServer,
                        Tenant, User)
from app.services.lifecycle import audit

router = APIRouter(prefix="/api", tags=["agents"])


def _tenant(db: Session, user: User) -> Tenant:
    return db.get(Tenant, user.tenant_id)


class AgentIn(BaseModel):
    slug: str
    name: str
    mission: str | None = None
    archetype_id: str | None = None
    risk_level: str = "minimo"
    risk_justification: str | None = None
    mcp_grants: list[dict] = []


def _user_grantable_servers(db: Session, user: User) -> set[str]:
    """Delegación acotada: admin/keyuser → todos los servers del tenant;
    usuario → solo los concedidos a sus agentes propios o por rol (MVP: todos
    menos los marcados 'restringido' — refinar con RoleMcpGrant)."""
    if user.profile in (PROFILE_ADMIN, PROFILE_KEYUSER):
        return {s.id for s in db.query(McpServer).filter_by(tenant_id=user.tenant_id)}
    # usuario: puede usar servers que ya tenga algún agente suyo o delegado
    from app.services.usage import scoped_agent_ids
    ids = scoped_agent_ids(db, user) or []
    return {r[0] for r in db.query(AgentMcpGrant.mcp_server_id)
            .filter(AgentMcpGrant.agent_id.in_(ids))} if ids else set()


@router.post("/agents")
def create_agent(data: AgentIn, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    tenant = _tenant(db, user)
    if user.profile == PROFILE_ADMIN:
        raise HTTPException(403, "El administrador no crea agentes de negocio")
    if user.profile == PROFILE_USER and not tenant.user_can_create_agents:
        raise HTTPException(403, "Tu empresa no permite crear agentes a usuarios")
    grantable = _user_grantable_servers(db, user)
    agent = Agent(tenant_id=user.tenant_id, department_id=user.department_id,
                  owner_user_id=user.id, slug=data.slug, name=data.name,
                  mission=data.mission, archetype_id=data.archetype_id,
                  risk_level=data.risk_level, risk_justification=data.risk_justification)
    db.add(agent)
    db.flush()
    for g in data.mcp_grants:
        sid = g.get("mcp_server_id")
        if sid not in grantable:
            raise HTTPException(403, "Delegación acotada: no tienes acceso a ese conector")
        level = g.get("access_level", "all")
        if level not in MCP_ACCESS:
            raise HTTPException(400, f"Nivel MCP inválido: {level}")
        db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=sid,
                             access_level=level, tool_allowlist=g.get("tool_ids")))
    audit(db, tenant.id, "humano", user.email, f"alta agente {agent.slug}",
          agent_id=agent.id)
    db.commit()
    return {"id": agent.id, "slug": agent.slug, "stage": agent.stage}


@router.get("/agents")
def list_agents(user: User = Depends(current_user), db: Session = Depends(get_db)):
    from app.services.usage import scoped_agent_ids
    ids = scoped_agent_ids(db, user)
    q = db.query(Agent).filter(Agent.tenant_id == user.tenant_id)
    if ids is not None:
        q = q.filter(Agent.id.in_(ids))
    return [{"id": a.id, "slug": a.slug, "name": a.name, "stage": a.stage,
             "risk_level": a.risk_level, "risk_score": a.risk_score,
             "blocked": a.blocked, "owner": a.owner_user_id}
            for a in q.order_by(Agent.created_at.desc())]


@router.get("/agents/{agent_id}")
def get_agent(agent_id: str, user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    a = db.get(Agent, agent_id)
    if not a or a.tenant_id != user.tenant_id:
        raise HTTPException(404, "Agente no encontrado")
    rels = [{"id": r.id, "version": r.version, "state": r.state,
             "created_at": r.created_at.isoformat()} for r in a.releases]
    return {"id": a.id, "slug": a.slug, "name": a.name, "mission": a.mission,
            "stage": a.stage, "risk_level": a.risk_level, "risk_score": a.risk_score,
            "risk_justification": a.risk_justification, "blocked": a.blocked,
            "owner_user_id": a.owner_user_id, "instructions_ack": a.instructions_ack,
            "releases": rels}


class DelegateIn(BaseModel):
    user_id: str
    permission: str = "ejecutar"


@router.post("/agents/{agent_id}/delegate")
def delegate(agent_id: str, data: DelegateIn,
             user: User = Depends(require_keyuser), db: Session = Depends(get_db)):
    """Key User asigna agentes a humanos de su equipo."""
    a = db.get(Agent, agent_id)
    target = db.get(User, data.user_id)
    if not a or a.tenant_id != user.tenant_id or not target or target.tenant_id != user.tenant_id:
        raise HTTPException(404, "Agente o usuario no encontrado")
    if user.profile != PROFILE_ADMIN and target.manager_id != user.id and target.id != user.id:
        raise HTTPException(403, "Solo a tu equipo")
    d = AgentDelegation(agent_id=agent_id, user_id=data.user_id, permission=data.permission)
    db.merge(d)
    db.commit()
    return {"ok": True}
