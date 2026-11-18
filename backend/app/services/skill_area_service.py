"""CRUD del árbol de áreas de capacidades (tipologías y subgrupos)."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload

from app.models.skill import Skill
from app.models.skill_area import SkillArea

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{1,79}$")

UNCLASSIFIED_SLUG = "sin-clasificar"
UNCLASSIFIED_NAME = "Sin clasificar"
UNCLASSIFIED_DESC = "Capacidades existentes que aún no tienen tipología."


def normalize_area_path(path: str | None, *, allow_empty: bool = False) -> str:
    raw = (path or "").strip().replace("\\", "/").strip("/")
    if not raw:
        if allow_empty:
            return ""
        raise HTTPException(status_code=400, detail="La ruta del área no puede estar vacía")
    parts = [p for p in raw.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise HTTPException(status_code=400, detail="Ruta de área inválida")
    return "/".join(parts) + "/"


def _validate_slug(slug: str) -> str:
    slug = (slug or "").strip().lower()
    if not _SLUG_RE.match(slug):
        raise HTTPException(
            status_code=400,
            detail="Slug inválido: minúsculas, números y guiones; 2-80 caracteres.",
        )
    return slug


def area_to_out(area: SkillArea, *, skill_count: int | None = None, child_count: int | None = None) -> dict[str, Any]:
    return {
        "id": str(area.id),
        "slug": area.slug,
        "name": area.name,
        "path": area.path,
        "description": area.description,
        "parent_id": str(area.parent_id) if area.parent_id else None,
        "sort_order": area.sort_order or 0,
        "skill_count": skill_count,
        "child_count": child_count,
        "updated_at": area.updated_at.isoformat() if area.updated_at else None,
    }


def get_area_by_id(db: Session, area_id: str) -> SkillArea:
    area = db.query(SkillArea).filter(SkillArea.id == area_id).first()
    if not area:
        raise HTTPException(status_code=404, detail="Área de capacidades no encontrada")
    return area


def get_area_by_path(db: Session, path: str) -> SkillArea:
    normalized = normalize_area_path(path)
    area = db.query(SkillArea).filter(SkillArea.path == normalized).first()
    if not area:
        raise HTTPException(status_code=404, detail="Área de capacidades no encontrada")
    return area


def get_area_by_path_or_none(db: Session, path: str | None) -> SkillArea | None:
    if not path:
        return None
    normalized = normalize_area_path(path, allow_empty=True)
    if not normalized:
        return None
    return db.query(SkillArea).filter(SkillArea.path == normalized).first()


def ensure_unclassified_area(db: Session) -> SkillArea:
    area = db.query(SkillArea).filter(SkillArea.path == f"{UNCLASSIFIED_SLUG}/").first()
    if area is not None:
        return area
    area = SkillArea(
        slug=UNCLASSIFIED_SLUG,
        name=UNCLASSIFIED_NAME,
        path=f"{UNCLASSIFIED_SLUG}/",
        description=UNCLASSIFIED_DESC,
        parent_id=None,
        sort_order=999,
    )
    db.add(area)
    db.flush()
    return area


def resolve_area(
    db: Session,
    *,
    area_id: str | None = None,
    area_path: str | None = None,
    required: bool = False,
) -> SkillArea | None:
    if area_id:
        return get_area_by_id(db, area_id)
    if area_path:
        return get_area_by_path(db, area_path)
    if required:
        return ensure_unclassified_area(db)
    return None


def list_root_areas(db: Session) -> list[dict[str, Any]]:
    ensure_unclassified_area(db)
    roots = (
        db.query(SkillArea)
        .filter(SkillArea.parent_id.is_(None))
        .order_by(SkillArea.sort_order, SkillArea.name)
        .all()
    )
    out: list[dict[str, Any]] = []
    for area in roots:
        skill_count = db.query(Skill).filter(Skill.area_id == area.id).count()
        child_count = db.query(SkillArea).filter(SkillArea.parent_id == area.id).count()
        out.append(area_to_out(area, skill_count=skill_count, child_count=child_count))
    return out


def _sibling_slug_taken(db: Session, *, parent_id: str | None, slug: str, exclude_id: str | None = None) -> bool:
    q = db.query(SkillArea).filter(SkillArea.slug == slug)
    if parent_id is None:
        q = q.filter(SkillArea.parent_id.is_(None))
    else:
        q = q.filter(SkillArea.parent_id == parent_id)
    if exclude_id:
        q = q.filter(SkillArea.id != exclude_id)
    return q.first() is not None


def create_area(db: Session, data: dict[str, Any]) -> SkillArea:
    slug = _validate_slug(data["slug"])
    name = (data.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="El nombre es obligatorio")
    parent_path = data.get("parent_path") or None
    parent: SkillArea | None = None
    if parent_path:
        parent = get_area_by_path(db, parent_path)
    parent_id = parent.id if parent else None
    if _sibling_slug_taken(db, parent_id=parent_id, slug=slug):
        raise HTTPException(status_code=409, detail="Ya existe un área con ese slug en este nivel")
    path = f"{parent.path}{slug}/" if parent else f"{slug}/"
    if db.query(SkillArea).filter(SkillArea.path == path).first():
        raise HTTPException(status_code=409, detail="Ya existe un área con esa ruta")
    area = SkillArea(
        slug=slug,
        name=name,
        path=path,
        description=(data.get("description") or None),
        parent_id=parent_id,
        sort_order=int(data.get("sort_order") or 0),
    )
    db.add(area)
    db.commit()
    db.refresh(area)
    return area


def update_area(db: Session, area_id: str, data: dict[str, Any]) -> SkillArea:
    area = get_area_by_id(db, area_id)
    if "name" in data and data["name"] is not None:
        name = str(data["name"]).strip()
        if not name:
            raise HTTPException(status_code=400, detail="El nombre es obligatorio")
        area.name = name
    if "description" in data:
        area.description = data["description"] or None
    if "sort_order" in data and data["sort_order"] is not None:
        area.sort_order = int(data["sort_order"])
    area.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(area)
    return area


def delete_area(db: Session, area_id: str) -> None:
    area = get_area_by_id(db, area_id)
    if area.path == f"{UNCLASSIFIED_SLUG}/":
        raise HTTPException(status_code=400, detail="No se puede eliminar el área «Sin clasificar»")
    if db.query(SkillArea).filter(SkillArea.parent_id == area.id).first():
        raise HTTPException(status_code=409, detail="No se puede eliminar: el área tiene subgrupos")
    if db.query(Skill).filter(Skill.area_id == area.id).first():
        raise HTTPException(status_code=409, detail="No se puede eliminar: el área tiene capacidades")
    db.delete(area)
    db.commit()


def get_tree(db: Session, path: str) -> dict[str, Any]:
    area = get_area_by_path(db, path)
    children = (
        db.query(SkillArea)
        .filter(SkillArea.parent_id == area.id)
        .order_by(SkillArea.sort_order, SkillArea.name)
        .all()
    )
    skills = (
        db.query(Skill)
        .options(joinedload(Skill.area))
        .filter(Skill.area_id == area.id)
        .order_by(Skill.name)
        .all()
    )
    entries: list[dict[str, Any]] = []
    for child in children:
        skill_count = db.query(Skill).filter(Skill.area_id == child.id).count()
        child_count = db.query(SkillArea).filter(SkillArea.parent_id == child.id).count()
        entries.append(
            {
                "kind": "folder",
                "id": str(child.id),
                "name": child.name,
                "path": child.path,
                "description": child.description,
                "slug": child.slug,
                "skill_count": skill_count,
                "child_count": child_count,
                "updated_at": child.updated_at.isoformat() if child.updated_at else None,
            }
        )
    for skill in skills:
        entries.append(
            {
                "kind": "skill",
                "slug": skill.slug,
                "name": skill.name,
                "version": skill.version,
                "status": skill.status,
                "summary": skill.summary,
                "updated_at": skill.updated_at.isoformat() if skill.updated_at else None,
            }
        )
    skill_count = len(skills)
    return {
        "path": area.path,
        "area": area_to_out(area, skill_count=skill_count, child_count=len(children)),
        "entries": entries,
    }
