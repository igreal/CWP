"""CWP 6.0 · «Mi Mini-yo»: agente generalista personal del usuario.

Un Mini-yo por persona: habla con todos los conectores MCP, usa todas las
skills, lee y escribe todo el conocimiento y se deja mensajes con el resto de
agentes por el bus. Solo hablando con él se gobierna CWP.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.tenancy import current_tenant_id, tenant_scope
from app.models.agent import Agent
from app.models.knowledge_area import KnowledgeArea
from app.models.mcp_server import McpServer
from app.models.skill import Skill
from app.models.tenant import TenantMembership
from app.models.user import User
from app.services.agent_catalog_service import create_agent, update_agent

MISION_MINIYO = (
    "Eres el Mini-yo de {nombre}: su agente generalista dentro de CWP. "
    "Trabajas en su nombre: puedes consultar cualquier conector, usar todas las skills, "
    "leer y escribir el conocimiento de la empresa y dejar instrucciones a los demás "
    "agentes por el bus de mensajería. Responde claro, ejecuta lo que te piden y, cuando "
    "una tarea sea de otro agente, coordínala con él por mensajería."
)


def _buscar_miniyo(db: Session, user: User) -> Agent | None:
    # El slug lo genera create_agent desde el nombre («Mini-yo de …» → mini_yo_de_…).
    return (
        db.query(Agent)
        .filter(Agent.owner_user_id == str(user.id), Agent.name.like("Mini-yo%"))
        .first()
    )


def _tenant_for_miniyo(db: Session, user: User) -> str:
    """Tenant de la petición si hay; si no, la primera membresía activa del usuario."""
    tid = current_tenant_id()
    if tid:
        return tid
    m = (
        db.query(TenantMembership)
        .filter(TenantMembership.user_id == str(user.id), TenantMembership.is_active.is_(True))
        .first()
    )
    if m is None:
        raise ValueError("No tienes ninguna empresa asignada para crear tu Mini-yo")
    return str(m.tenant_id)


def _ensure_membership(db: Session, user: User, tenant_id: str) -> None:
    """El Mini-yo es «del usuario» y lo valida como responsable: si navega por una
    empresa sin ser miembro (p. ej. superadmin vía selector), lo damos de alta
    con nivel básico para que el agente pueda crearse."""
    m = (
        db.query(TenantMembership)
        .filter(
            TenantMembership.user_id == str(user.id),
            TenantMembership.tenant_id == str(tenant_id),
        )
        .first()
    )
    if m is not None and m.is_active:
        return
    if m is not None:
        m.is_active = True
    else:
        from app.services.department_service import default_department

        dept = default_department(db)
        db.add(
            TenantMembership(
                tenant_id=tenant_id,
                user_id=str(user.id),
                is_active=True,
                department_id=str(dept.id) if dept else None,
                level="user",
            )
        )
    db.flush()


def ensure_miniyo(db: Session, user: User) -> Agent:
    """Devuelve el Mini-yo del usuario, creándolo con acceso total si no existe."""
    # Agent es TenantScoped: sin empresa en contexto el flush falla (p. ej. superadmin
    # en el dominio raíz). Creamos siempre bajo el tenant resuelto.
    with tenant_scope(_tenant_for_miniyo(db, user)):
        _ensure_membership(db, user, str(current_tenant_id()))
        return _ensure_in_tenant(db, user)


def _ensure_in_tenant(db: Session, user: User) -> Agent:
    agente = _buscar_miniyo(db, user)

    # «full»: todas las tools clasificadas de cada conector del tenant (read, write y external).
    mcp_grants = [{"mcp_slug": s.slug, "access_level": "full"} for s in db.query(McpServer).all()]
    knowledge_grants = [
        {"area_slug": a.slug, "access_level": "write"} for a in db.query(KnowledgeArea).all()
    ]
    skill_slugs = [s.slug for s in db.query(Skill).all()]

    if agente is None:
        agente = create_agent(
            db,
            {
                "name": f"Mini-yo de {user.first_name or user.email}",
                "icon": "🧠",
                "type": "own",
                "mode": "reactive",
                "mission": MISION_MINIYO.format(nombre=user.first_name or user.email),
                "reglas": [
                    "Actúas siempre en nombre de tu persona: respeta sus permisos y su departamento.",
                    "Antes de delegar en otro agente, comprueba que existe y es el adecuado.",
                    "Si una acción tiene efecto externo, pide confirmación salvo que ya esté aprobada.",
                ],
                "owner_user_id": str(user.id),
                # Tiene todas las tools del catálogo: resolución perezosa vía buscar_tools.
                "response_config": {"lazy_tools": True},
                "skill_slugs": skill_slugs,
                "mcp_grants": mcp_grants,
                "knowledge_grants": knowledge_grants,
            },
            user,
        )
        # El plan/cuota se valida dentro de create_agent; si el plan no admite más
        # agentes el Mini-yo no se crea (la API devuelve el error al usuario).
        return agente

    # Ya existe: refresca sus capacidades con lo que haya ahora (nuevas skills,
    # conectores o áreas aparecidas desde que se creó).
    update_agent(
        db,
        agente,
        {
            "skill_slugs": skill_slugs,
            "mcp_grants": mcp_grants,
            "knowledge_grants": knowledge_grants,
        },
    )
    if not (agente.response_config or {}).get("lazy_tools"):
        agente.response_config = {**(agente.response_config or {}), "lazy_tools": True}
        db.commit()
    return agente
