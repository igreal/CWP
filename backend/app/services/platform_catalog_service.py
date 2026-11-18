"""CRUD de skills con versionado, historial y validación MCP.

El conocimiento vive en Blob Storage (ver knowledge_storage / knowledge_tools);
las skills lo referencian por ruta dentro de su propio texto.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload

from app.models.agent import Agent
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.skill import Skill
from app.services.inbox_service import record_audit
from app.services.skill_area_service import resolve_area
from app.services.skill_done_when import normalize_done_when

SLUG_RE = re.compile(r"^[a-z][a-z0-9_-]{1,78}[a-z0-9]$")
STATUS_PUBLISHED = "publicado"
STATUS_DRAFT = "borrador"
STATUS_ARCHIVED = "archivado"
STATUS_LEGACY_PROTOTYPE = "prototipo"
RUNTIME_STATUSES = frozenset({STATUS_PUBLISHED, STATUS_LEGACY_PROTOTYPE})


def is_runtime_active(status: str | None) -> bool:
    return (status or "") in RUNTIME_STATUSES


_SKILL_SEQ_RE = re.compile(r"(?i)sk(\d+)")


def skill_sort_key(skill: Skill) -> tuple[int, str, str]:
    """Orden de catálogo: sk1_ / sk2_ / sk3_ en el slug, luego nombre."""
    slug = skill.slug or ""
    name = (skill.name or "").lower()
    match = _SKILL_SEQ_RE.search(slug)
    seq = int(match.group(1)) if match else 10_000
    return (seq, name, slug)


def filter_runtime_skills(skills: list[Skill] | None) -> list[Skill]:
    return sorted(
        [s for s in (skills or []) if is_runtime_active(s.status)],
        key=skill_sort_key,
    )


def _validate_slug(slug: str) -> str:
    slug = (slug or "").strip().lower()
    if not SLUG_RE.match(slug):
        raise HTTPException(
            status_code=400,
            detail="Slug inválido: minúsculas, números, guiones; 3-80 caracteres.",
        )
    return slug


def _actor_label(user) -> str:
    return getattr(user, "email", None) or getattr(user, "name", None) or "usuario"


def _now_iso() -> str:
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def _now_label() -> str:
    return datetime.utcnow().strftime("%d/%m/%Y")


def _next_version(current: str) -> str:
    m = re.match(r"^v(\d+)$", (current or "v0").strip(), re.I)
    n = int(m.group(1)) if m else 0
    return f"v{n + 1}"


def _append_history(
    entity: Skill,
    *,
    action: str,
    actor: str,
    snapshot: dict[str, Any],
) -> None:
    entry = {
        "version": entity.version,
        "at": _now_iso(),
        "by": actor,
        "action": action,
        "snapshot": snapshot,
    }
    history = list(entity.history or [])
    history.insert(0, entry)
    entity.history = history[:50]


def _skill_snapshot(skill: Skill) -> dict[str, Any]:
    return {
        "name": skill.name,
        "version": skill.version,
        "status": skill.status,
        "owner": skill.owner,
        "owner_user_id": str(skill.owner_user_id) if skill.owner_user_id else None,
        "summary": skill.summary,
        "description": skill.description,
        "flujo": skill.flujo or [],
        "reglas": skill.reglas or [],
        "done_when": normalize_done_when(skill.done_when),
        "required_tools": skill.required_tools or [],
        "guardrails": skill.guardrails or [],
    }


def _audit_catalog(
    db: Session,
    *,
    action: str,
    slug: str,
    actor: str,
    detail: str | None = None,
) -> None:
    ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    record_audit(
        db,
        correlation_id=f"cfg-catalog-{slug}-{ts}",
        actor_type="user",
        actor_label=actor,
        action=action,
        detail=detail,
        result="OK",
    )


def list_mcp_tool_names(db: Session) -> dict[str, set[str]]:
    """Mapa mcp_slug -> set(tool_name)."""
    out: dict[str, set[str]] = {}
    servers = db.query(McpServer).options(joinedload(McpServer.tools)).all()
    for server in servers:
        names = {t.name for t in (server.tools or [])}
        out[server.slug] = names
    return out


def validate_skill_tools(
    db: Session,
    required_tools: list[Any],
) -> dict[str, list[str]]:
    catalog = list_mcp_tool_names(db)
    all_tools: set[str] = set()
    for names in catalog.values():
        all_tools.update(names)

    valid: list[str] = []
    orphan: list[str] = []
    for item in required_tools or []:
        if isinstance(item, str):
            name = item.strip()
            mcp = None
        elif isinstance(item, dict):
            name = str(item.get("tool") or item.get("name") or "").strip()
            mcp = str(item.get("mcp") or "").strip() or None
        else:
            continue
        if not name:
            continue
        label = f"{mcp}/{name}" if mcp else name
        if mcp and mcp in catalog and name in catalog[mcp]:
            valid.append(label)
        elif not mcp and name in all_tools:
            valid.append(label)
        else:
            orphan.append(label)
    return {"valid": valid, "orphan": orphan}


def skill_to_out(skill: Skill, db: Session) -> dict[str, Any]:
    tool_validation = validate_skill_tools(db, skill.required_tools or [])
    area = skill.area
    return {
        "slug": skill.slug,
        "name": skill.name,
        "version": skill.version,
        "status": skill.status,
        "summary": skill.summary,
        "owner_user_id": str(skill.owner_user_id) if skill.owner_user_id else None,
        "owner": skill.owner,
        "description": skill.description,
        "flujo": skill.flujo or [],
        "reglas": skill.reglas or [],
        "done_when": normalize_done_when(skill.done_when),
        "required_tools": skill.required_tools or [],
        "guardrails": skill.guardrails or [],
        "agent_slugs": [a.slug for a in skill.agents],
        "history": skill.history or [],
        "updated_at": skill.updated_at.isoformat() if skill.updated_at else None,
        "tool_validation": tool_validation,
        "area_id": str(area.id) if area else (str(skill.area_id) if skill.area_id else None),
        "area_path": area.path if area else None,
        "area_name": area.name if area else None,
    }


def list_skills(db: Session, area_path: str | None = None) -> list[Skill]:
    q = db.query(Skill).options(joinedload(Skill.area)).order_by(Skill.name)
    if area_path:
        from app.services.skill_area_service import get_area_by_path

        area = get_area_by_path(db, area_path)
        q = q.filter(Skill.area_id == area.id)
    return q.all()


def skill_to_brief(skill: Skill) -> dict[str, Any]:
    area = skill.area
    return {
        "slug": skill.slug,
        "name": skill.name,
        "version": skill.version,
        "status": skill.status,
        "summary": skill.summary,
        "updated_at": skill.updated_at.isoformat() if skill.updated_at else None,
        "area_id": str(area.id) if area else (str(skill.area_id) if skill.area_id else None),
        "area_path": area.path if area else None,
        "area_name": area.name if area else None,
    }


def get_skill(db: Session, slug: str) -> Skill:
    skill = (
        db.query(Skill)
        .options(joinedload(Skill.agents), joinedload(Skill.area))
        .filter(Skill.slug == slug)
        .first()
    )
    if not skill:
        raise HTTPException(status_code=404, detail="Capacidad no encontrada")
    return skill


def create_skill(db: Session, data: dict[str, Any], user) -> Skill:
    slug = _validate_slug(data["slug"])
    if db.query(Skill).filter(Skill.slug == slug).first():
        raise HTTPException(status_code=409, detail="Ya existe una capacidad con ese slug")
    area = resolve_area(
        db,
        area_id=data.get("area_id"),
        area_path=data.get("area_path"),
        required=True,
    )
    skill = Skill(
        slug=slug,
        name=data["name"].strip(),
        version="v1",
        status=STATUS_DRAFT,
        summary=data.get("summary"),
        description=data.get("description"),
        flujo=data.get("flujo") or [],
        reglas=data.get("reglas") or [],
        done_when=normalize_done_when(data.get("done_when")),
        required_tools=data.get("required_tools") or [],
        guardrails=data.get("guardrails") or [],
        history=[],
        area_id=area.id if area else None,
    )
    db.add(skill)
    db.flush()
    if "owner_user_id" in data or "owner" in data:
        from app.services.owner_user_service import apply_owner_from_payload

        apply_owner_from_payload(db, skill, data)
    actor = _actor_label(user)
    _audit_catalog(db, action="skill.create", slug=slug, actor=actor, detail=skill.name)
    db.commit()
    db.refresh(skill)
    return get_skill(db, slug)


def update_skill(db: Session, slug: str, data: dict[str, Any], user) -> Skill:
    skill = get_skill(db, slug)
    if skill.status == STATUS_ARCHIVED:
        raise HTTPException(status_code=400, detail="No se puede editar una capacidad archivada")
    actor = _actor_label(user)
    for field in ("name", "summary", "description"):
        if field in data and data[field] is not None:
            setattr(skill, field, data[field])
    if "owner_user_id" in data or "owner" in data:
        from app.services.owner_user_service import apply_owner_from_payload

        apply_owner_from_payload(db, skill, data)
    for field in ("flujo", "reglas", "required_tools", "guardrails"):
        if field in data and data[field] is not None:
            setattr(skill, field, data[field])
    if "done_when" in data and data["done_when"] is not None:
        skill.done_when = normalize_done_when(data["done_when"])
    if "area_id" in data or "area_path" in data:
        area = resolve_area(
            db,
            area_id=data.get("area_id"),
            area_path=data.get("area_path"),
            required=True,
        )
        skill.area_id = area.id if area else None
    skill.updated_at = datetime.utcnow()
    _audit_catalog(db, action="skill.update", slug=slug, actor=actor)
    db.commit()
    return get_skill(db, slug)


def import_skills(
    db: Session, items: list[dict[str, Any]], user, *, publish: bool = False
) -> list[dict[str, Any]]:
    """Upsert por slug desde fichero: crea o actualiza cada skill y opcionalmente la publica.

    Cada item usa el mismo contrato que crear/editar; los campos ausentes en el
    fichero no se tocan al actualizar. El import es incremental: si un item
    falla, los anteriores quedan aplicados y el error nombra el slug.
    """
    results: list[dict[str, Any]] = []
    for data in items:
        slug = _validate_slug(str(data.get("slug") or ""))
        try:
            exists = db.query(Skill).filter(Skill.slug == slug).first() is not None
            if exists:
                skill = update_skill(db, slug, data, user)
                action = "updated"
            else:
                if not str(data.get("name") or "").strip():
                    raise HTTPException(status_code=400, detail="name es obligatorio al crear")
                skill = create_skill(db, data, user)
                action = "created"
            if publish:
                skill = publish_skill(db, slug, user)
        except HTTPException as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail=f"«{slug}»: {exc.detail} (las skills anteriores del fichero ya quedaron aplicadas)",
            ) from exc
        results.append(
            {"slug": skill.slug, "action": action, "version": skill.version, "status": skill.status}
        )
    return results


def publish_skill(db: Session, slug: str, user) -> Skill:
    skill = get_skill(db, slug)
    if skill.status == STATUS_ARCHIVED:
        raise HTTPException(status_code=400, detail="No se puede publicar una capacidad archivada")
    actor = _actor_label(user)
    _append_history(skill, action="published", actor=actor, snapshot=_skill_snapshot(skill))
    skill.version = _next_version(skill.version)
    skill.status = STATUS_PUBLISHED
    skill.updated_at = datetime.utcnow()
    _audit_catalog(db, action="skill.publish", slug=slug, actor=actor, detail=skill.version)
    db.commit()
    return get_skill(db, slug)


def archive_skill(db: Session, slug: str, user) -> Skill:
    skill = get_skill(db, slug)
    actor = _actor_label(user)
    _append_history(skill, action="archived", actor=actor, snapshot=_skill_snapshot(skill))
    skill.status = STATUS_ARCHIVED
    skill.updated_at = datetime.utcnow()
    _audit_catalog(db, action="skill.archive", slug=slug, actor=actor)
    db.commit()
    return get_skill(db, slug)


def rollback_skill(db: Session, slug: str, version_index: int, user) -> Skill:
    skill = get_skill(db, slug)
    history = list(skill.history or [])
    if version_index < 0 or version_index >= len(history):
        raise HTTPException(status_code=400, detail="Entrada de historial no válida")
    entry = history[version_index]
    snap = entry.get("snapshot") or {}
    actor = _actor_label(user)
    _append_history(skill, action="rollback", actor=actor, snapshot=_skill_snapshot(skill))
    for field in (
        "name", "owner", "summary", "description", "flujo", "reglas",
        "done_when", "required_tools", "guardrails",
    ):
        if field in snap:
            if field == "done_when":
                setattr(skill, field, normalize_done_when(snap[field]))
            else:
                setattr(skill, field, snap[field])
    skill.status = STATUS_DRAFT
    skill.updated_at = datetime.utcnow()
    _audit_catalog(
        db,
        action="skill.rollback",
        slug=slug,
        actor=actor,
        detail=str(entry.get("version")),
    )
    db.commit()
    return get_skill(db, slug)


def delete_skill(db: Session, slug: str, user) -> None:
    skill = get_skill(db, slug)
    if skill.agents:
        slugs = ", ".join(a.slug for a in skill.agents)
        raise HTTPException(
            status_code=409,
            detail=f"No se puede eliminar: hay agentes que usan esta capacidad ({slugs})",
        )
    actor = _actor_label(user)
    _audit_catalog(db, action="skill.delete", slug=slug, actor=actor)
    db.delete(skill)
    db.commit()
