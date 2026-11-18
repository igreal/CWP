"""Resolución de acceso a la base de conocimiento por áreas.

Espejo del patrón MCP: el agente tiene grants por área y el rol del usuario
también; en chat el acceso efectivo es la intersección (nivel mínimo). En
ciclos autónomos aplica solo el grant del agente (actor = agente), igual que
con las tools MCP. Fail-closed: sin grant no hay área.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session, joinedload

from app.models.agent import Agent
from app.models.knowledge_area import AgentKnowledgeGrant, KnowledgeArea, RoleKnowledgeGrant
from app.models.role import Role
from app.models.user import User

KNOWLEDGE_ACCESS_READ = "read"
KNOWLEDGE_ACCESS_WRITE = "write"
KNOWLEDGE_ACCESS_LEVELS: tuple[str, ...] = (KNOWLEDGE_ACCESS_READ, KNOWLEDGE_ACCESS_WRITE)


def normalize_knowledge_level(value: str | None) -> str:
    normalized = (value or "").strip().lower()
    return normalized if normalized in KNOWLEDGE_ACCESS_LEVELS else KNOWLEDGE_ACCESS_READ


@dataclass(frozen=True)
class KnowledgeAreaGrant:
    slug: str
    name: str
    path_prefix: str
    description: str | None
    level: str  # read | write
    general: bool = False  # CWP 5.0: conocimiento general de la empresa (todos los departamentos)


@dataclass
class KnowledgeAccess:
    """Áreas accesibles con su nivel. Vacío = sin acceso a conocimiento."""

    areas: dict[str, KnowledgeAreaGrant] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return bool(self.areas)

    @property
    def can_write_any(self) -> bool:
        return any(g.level == KNOWLEDGE_ACCESS_WRITE for g in self.areas.values())

    def area_for_path(self, path: str) -> KnowledgeAreaGrant | None:
        for grant in self.areas.values():
            if path == grant.path_prefix.rstrip("/") or path.startswith(grant.path_prefix):
                return grant
        return None

    def can_read(self, path: str) -> bool:
        return self.area_for_path(path) is not None

    def can_write(self, path: str) -> bool:
        grant = self.area_for_path(path)
        return grant is not None and grant.level == KNOWLEDGE_ACCESS_WRITE


def _grant_from_area(area: KnowledgeArea, level: str, *, can_edit_general: bool = False) -> KnowledgeAreaGrant:
    general = getattr(area, "department_id", None) is None
    lvl = normalize_knowledge_level(level)
    if general and not can_edit_general:
        # CWP 5.0: el conocimiento general lo leen todos los departamentos; solo lo cambia
        # el administrador de la empresa (o el superadmin).
        lvl = KNOWLEDGE_ACCESS_READ
    return KnowledgeAreaGrant(
        slug=area.slug,
        name=area.name,
        path_prefix=area.path_prefix,
        description=area.description,
        level=lvl,
        general=general,
    )


def _can_edit_general(db: Session, user: User) -> bool:
    try:
        from app.services.department_service import is_company_admin

        return is_company_admin(db, user)
    except Exception:  # noqa: BLE001
        return False


def resolve_agent_knowledge_access(agent: Agent | None) -> KnowledgeAccess:
    if agent is None:
        return KnowledgeAccess()
    areas: dict[str, KnowledgeAreaGrant] = {}
    for grant in agent.knowledge_grants or []:
        if grant.area is not None:
            areas[grant.area.slug] = _grant_from_area(grant.area, grant.access_level)
    return KnowledgeAccess(areas=areas)


def resolve_user_knowledge_access(db: Session, user: User | None) -> KnowledgeAccess:
    if user is None:
        return KnowledgeAccess()

    from app.core.dependencies import is_platform_admin

    edit_general = _can_edit_general(db, user)
    if is_platform_admin(db, user):
        # Bypass de admin: todas las áreas visibles (su departamento + generales) con escritura.
        areas = db.query(KnowledgeArea).all()
        return KnowledgeAccess(
            areas={a.slug: _grant_from_area(a, KNOWLEDGE_ACCESS_WRITE, can_edit_general=edit_general) for a in areas}
        )

    if not user.role_id:
        return KnowledgeAccess()

    role = (
        db.query(Role)
        .options(joinedload(Role.knowledge_grants).joinedload(RoleKnowledgeGrant.area))
        .filter(Role.id == user.role_id)
        .first()
    )
    if not role:
        return KnowledgeAccess()
    areas: dict[str, KnowledgeAreaGrant] = {}
    for grant in role.knowledge_grants or []:
        if grant.area is not None:
            areas[grant.area.slug] = _grant_from_area(grant.area, grant.access_level, can_edit_general=edit_general)
    return KnowledgeAccess(areas=areas)


def combine_knowledge_access(
    agent_access: KnowledgeAccess, user_access: KnowledgeAccess
) -> KnowledgeAccess:
    """Intersección agente ∩ usuario con nivel mínimo (write solo si ambos write)."""
    areas: dict[str, KnowledgeAreaGrant] = {}
    for slug, agent_grant in agent_access.areas.items():
        user_grant = user_access.areas.get(slug)
        if user_grant is None:
            continue
        level = (
            KNOWLEDGE_ACCESS_WRITE
            if agent_grant.level == KNOWLEDGE_ACCESS_WRITE
            and user_grant.level == KNOWLEDGE_ACCESS_WRITE
            else KNOWLEDGE_ACCESS_READ
        )
        areas[slug] = KnowledgeAreaGrant(
            slug=agent_grant.slug,
            name=agent_grant.name,
            path_prefix=agent_grant.path_prefix,
            description=agent_grant.description,
            level=level,
            general=agent_grant.general,
        )
    return KnowledgeAccess(areas=areas)


def load_agent_knowledge_access(db: Session, agent_id: str) -> KnowledgeAccess:
    agent = (
        db.query(Agent)
        .options(joinedload(Agent.knowledge_grants).joinedload(AgentKnowledgeGrant.area))
        .filter(Agent.id == agent_id)
        .first()
    )
    return resolve_agent_knowledge_access(agent)
