"""Permisos de uso/edición por agente (rol o usuario)."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.dependencies import _is_platform_admin, _is_platform_superadmin, _user_permission_names
from app.core.page_permissions import role_has_page_edit
from app.models.agent import Agent
from app.models.agent_access import AgentAccess
from app.models.role import Role
from app.models.user import User

LEVEL_USE = "use"
LEVEL_EDIT = "edit"
VALID_LEVELS = {LEVEL_USE, LEVEL_EDIT}
VALID_PRINCIPALS = {"user", "role"}


def _level_rank(level: str) -> int:
    return 2 if level == LEVEL_EDIT else 1


def list_access(db: Session, agent: Agent) -> list[AgentAccess]:
    return (
        db.query(AgentAccess)
        .filter(AgentAccess.agent_id == agent.id)
        .order_by(AgentAccess.principal_type, AgentAccess.level)
        .all()
    )


def replace_access(db: Session, agent: Agent, grants: list[dict[str, Any]]) -> list[AgentAccess]:
    db.query(AgentAccess).filter(AgentAccess.agent_id == agent.id).delete()
    created: list[AgentAccess] = []
    seen: set[tuple[str, str]] = set()
    for raw in grants:
        ptype = str(raw.get("principal_type") or "").strip()
        pid = str(raw.get("principal_id") or "").strip()
        level = str(raw.get("level") or LEVEL_USE).strip()
        if ptype not in VALID_PRINCIPALS or not pid or level not in VALID_LEVELS:
            raise ValueError("Grant de acceso inválido")
        key = (ptype, pid)
        if key in seen:
            continue
        seen.add(key)
        row = AgentAccess(agent_id=agent.id, principal_type=ptype, principal_id=pid, level=level)
        db.add(row)
        created.append(row)
    db.commit()
    return list_access(db, agent)


def grant_user(db: Session, agent: Agent, user: User, level: str = LEVEL_EDIT) -> None:
    existing = (
        db.query(AgentAccess)
        .filter(
            AgentAccess.agent_id == agent.id,
            AgentAccess.principal_type == "user",
            AgentAccess.principal_id == user.id,
        )
        .first()
    )
    if existing:
        if _level_rank(level) > _level_rank(existing.level):
            existing.level = level
        return
    db.add(AgentAccess(agent_id=agent.id, principal_type="user", principal_id=user.id, level=level))


def _matching_grants(db: Session, agent: Agent, user: User) -> list[AgentAccess]:
    principals: list[tuple[str, str]] = [("user", str(user.id))]
    if user.role_id:
        principals.append(("role", str(user.role_id)))
    rows = db.query(AgentAccess).filter(AgentAccess.agent_id == agent.id).all()
    return [r for r in rows if (r.principal_type, str(r.principal_id)) in set(principals)]


def _platform_agent_admin(db: Session, user: User) -> bool:
    """Super admin y rol admin de plataforma (mismo criterio que MCP / inbox routing)."""
    return _is_platform_admin(db, user)


def _page_agentes_edit(db: Session, user: User) -> bool:
    names = _user_permission_names(db, user)
    return role_has_page_edit(names, "agentes")


def user_can_use_agent(db: Session, agent: Agent, user: User) -> bool:
    from app.services.agent_catalog_service import is_archived

    if not agent.enabled or is_archived(agent):
        return False
    if _platform_agent_admin(db, user):
        return True
    return bool(_matching_grants(db, agent, user))


def user_can_edit_agent(db: Session, agent: Agent, user: User) -> bool:
    if _platform_agent_admin(db, user) or _page_agentes_edit(db, user):
        return True
    return any(g.level == LEVEL_EDIT for g in _matching_grants(db, agent, user))


def access_to_out(db: Session, rows: list[AgentAccess]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows:
        label = row.principal_id
        if row.principal_type == "user":
            user = db.query(User).filter(User.id == row.principal_id).first()
            label = user.email if user else row.principal_id
        else:
            role = db.query(Role).filter(Role.id == row.principal_id).first()
            label = role.name if role else row.principal_id
        out.append(
            {
                "id": row.id,
                "principal_type": row.principal_type,
                "principal_id": row.principal_id,
                "principal_label": label,
                "level": row.level,
            }
        )
    return out
