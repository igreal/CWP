"""Gestión de áreas de conocimiento y grants (roles y agentes).

Las áreas son la unidad de segmentación de la base de conocimiento: un prefijo
de ruta del contenedor + nombre de negocio. Aquí vive su CRUD y la sincronización
de grants; la resolución de acceso en runtime está en knowledge_access.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.knowledge_area import AgentKnowledgeGrant, KnowledgeArea, RoleKnowledgeGrant
from app.models.role import Role
from app.services.knowledge_access import (
    KNOWLEDGE_ACCESS_LEVELS,
    normalize_knowledge_level,
)

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{1,79}$")

KNOWLEDGE_GRANT_NONE = "none"

GENERAL_AREA_SLUG = "general"
GENERAL_AREA_NAME = "General"
GENERAL_AREA_DESC = (
    "Conocimiento general migrado del catálogo SQL (criterios, políticas y glosarios)."
)

AREA_README_TEMPLATE = """# {name}

{description}

Este es el índice del área «{name}». Describe aquí qué documentos y plantillas
contiene la carpeta y cuándo usar cada uno, para que agentes y personas puedan
navegar el conocimiento sin abrir documentos a ciegas.

## Documentos

(aún no hay documentos)
"""


def list_areas(db: Session) -> list[KnowledgeArea]:
    return db.query(KnowledgeArea).order_by(KnowledgeArea.name).all()


def ensure_general_area(db: Session) -> KnowledgeArea:
    """Área «general» usada por la migración y los seeds. Idempotente."""
    area = get_area(db, GENERAL_AREA_SLUG)
    if area is not None:
        return area
    from app.core.tenancy import mark_general

    area = mark_general(KnowledgeArea(
        slug=GENERAL_AREA_SLUG,
        name=GENERAL_AREA_NAME,
        path_prefix=f"{GENERAL_AREA_SLUG}/",
        description=GENERAL_AREA_DESC,
    ))
    db.add(area)
    db.flush()
    return area


def ensure_agent_area_grant(
    db: Session,
    agent: Agent,
    area: KnowledgeArea,
    access_level: str = "read",
) -> bool:
    """Concede acceso al área si no lo tiene. Devuelve True si creó el grant."""
    found = (
        db.query(AgentKnowledgeGrant)
        .filter(
            AgentKnowledgeGrant.agent_id == agent.id,
            AgentKnowledgeGrant.area_id == area.id,
        )
        .first()
    )
    if found is not None:
        return False
    db.add(
        AgentKnowledgeGrant(
            agent_id=agent.id, area_id=area.id, access_level=access_level
        )
    )
    return True


def grant_general_read_if_needed(
    db: Session, agent: Agent, knowledge_slugs: list[str] | None
) -> bool:
    """Seeds: si el agente tenía documentos, concédele lectura del área general."""
    if not knowledge_slugs:
        return False
    return ensure_agent_area_grant(db, agent, ensure_general_area(db), access_level="read")


def get_area(db: Session, slug: str) -> KnowledgeArea | None:
    return db.query(KnowledgeArea).filter(KnowledgeArea.slug == slug).first()


def create_area(db: Session, data: dict[str, Any]) -> KnowledgeArea:
    slug = str(data.get("slug") or "").strip().lower()
    if not _SLUG_RE.match(slug):
        raise ValueError(
            "Slug de área inválido: usa minúsculas, números, guiones o guiones bajos (2-80 caracteres)."
        )
    name = str(data.get("name") or "").strip()
    if not name:
        raise ValueError("El nombre del área es obligatorio")
    if get_area(db, slug):
        raise ValueError(f"Ya existe un área con slug «{slug}»")
    # CWP 5.0: las áreas de departamento viven bajo la carpeta del departamento.
    from app.core.tenancy import current_department_id, mark_general

    general = bool(data.get("general"))
    prefix = f"{slug}/"
    dept = None
    if not general and current_department_id():
        from app.models.department import Department

        dept = db.get(Department, current_department_id())
        if dept is not None and not dept.is_default:
            prefix = f"d/{dept.slug}/{slug}/"
    from app.models.knowledge_area import KnowledgeArea as _KA

    if db.query(_KA).filter(_KA.path_prefix == prefix).execution_options(
            cwp_skip_department_filter=True).first():
        raise ValueError(f"La carpeta {prefix} ya está en uso")
    area = KnowledgeArea(
        slug=slug,
        name=name,
        path_prefix=prefix,
        description=(data.get("description") or "").strip() or None,
    )
    if general:
        mark_general(area)
    db.add(area)
    db.flush()

    # README índice inicial: el grafo nace navegable.
    from app.services.knowledge_storage import get_knowledge_storage

    storage = get_knowledge_storage()
    readme_path = f"{prefix}README.md"
    if not storage.exists(readme_path):
        storage.save(
            readme_path,
            AREA_README_TEMPLATE.format(
                name=name, description=area.description or ""
            ).encode("utf-8"),
        )
    db.commit()
    db.refresh(area)
    return area


def update_area(db: Session, area: KnowledgeArea, data: dict[str, Any]) -> KnowledgeArea:
    if "name" in data and data["name"] is not None:
        name = str(data["name"]).strip()
        if not name:
            raise ValueError("El nombre del área no puede estar vacío")
        area.name = name
    if "description" in data:
        area.description = (str(data["description"] or "")).strip() or None
    area.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(area)
    return area


def delete_area(db: Session, area: KnowledgeArea) -> None:
    """Elimina el área y sus grants. Bloquea si aún tiene contenido en el blob."""
    from app.services.knowledge_storage import get_knowledge_storage

    entries = get_knowledge_storage().list(area.path_prefix)
    non_readme = [e for e in entries if e.is_folder or e.name != "README.md"]
    if non_readme:
        raise ValueError(
            "El área tiene contenido en la base de conocimiento. Borra o mueve sus documentos antes de eliminarla."
        )
    for entry in entries:
        if not entry.is_folder:
            get_knowledge_storage().delete(entry.path)
    db.delete(area)
    db.commit()


def _normalize_grant_level(raw: str | None) -> str:
    level = (raw or "").strip().lower()
    if level == KNOWLEDGE_GRANT_NONE:
        return KNOWLEDGE_GRANT_NONE
    if level in KNOWLEDGE_ACCESS_LEVELS:
        return level
    raise ValueError(f"Nivel de acceso a conocimiento inválido: {raw}")


def sync_role_knowledge_grants(
    db: Session, role: Role, grants: list[dict[str, Any]]
) -> None:
    areas_by_slug = {a.slug: a for a in list_areas(db)}
    desired: dict[str, str] = {}
    for item in grants:
        slug = str(item.get("area_slug") or "").strip()
        area = areas_by_slug.get(slug)
        if not area:
            raise ValueError(f"Área de conocimiento no encontrada: {slug}")
        level = _normalize_grant_level(item.get("access_level"))
        if level != KNOWLEDGE_GRANT_NONE:
            desired[str(area.id)] = level

    existing = {str(g.area_id): g for g in role.knowledge_grants or []}
    for area_id, grant in existing.items():
        if area_id not in desired:
            db.delete(grant)
        else:
            grant.access_level = desired[area_id]
    for area_id, level in desired.items():
        if area_id not in existing:
            db.add(RoleKnowledgeGrant(role_id=role.id, area_id=area_id, access_level=level))


def sync_agent_knowledge_grants(
    db: Session, agent: Agent, grants: list[dict[str, Any]]
) -> None:
    areas_by_slug = {a.slug: a for a in list_areas(db)}
    desired: dict[str, str] = {}
    for item in grants:
        slug = str(item.get("area_slug") or "").strip()
        area = areas_by_slug.get(slug)
        if not area:
            raise ValueError(f"Área de conocimiento no encontrada: {slug}")
        level = _normalize_grant_level(item.get("access_level"))
        if level != KNOWLEDGE_GRANT_NONE:
            desired[str(area.id)] = level

    existing = {str(g.area_id): g for g in agent.knowledge_grants or []}
    for area_id, grant in existing.items():
        if area_id not in desired:
            db.delete(grant)
        else:
            grant.access_level = desired[area_id]
    for area_id, level in desired.items():
        if area_id not in existing:
            db.add(AgentKnowledgeGrant(agent_id=agent.id, area_id=area_id, access_level=level))


def agent_knowledge_grants_out(db: Session, agent: Agent) -> list[dict[str, str]]:
    """Todas las áreas con el nivel del agente (none si no tiene grant)."""
    level_by_area = {
        str(g.area_id): normalize_knowledge_level(g.access_level)
        for g in agent.knowledge_grants or []
    }
    return [
        {
            "area_slug": area.slug,
            "area_name": area.name,
            "access_level": level_by_area.get(str(area.id), KNOWLEDGE_GRANT_NONE),
        }
        for area in list_areas(db)
    ]


def role_knowledge_grants_out(db: Session, role: Role, *, admin_bypass: bool) -> list[dict[str, str]]:
    level_by_area = {
        str(g.area_id): normalize_knowledge_level(g.access_level)
        for g in role.knowledge_grants or []
    }
    return [
        {
            "area_slug": area.slug,
            "area_name": area.name,
            "access_level": "write"
            if admin_bypass
            else level_by_area.get(str(area.id), KNOWLEDGE_GRANT_NONE),
        }
        for area in list_areas(db)
    ]
