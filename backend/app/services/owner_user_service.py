"""Responsable de agente/capacidad vinculado a User."""
from __future__ import annotations

from app.services.tenant_service import scope_users as _scope_users  # noqa: E402

from typing import Any

from sqlalchemy.orm import Session

from app.models.user import User


def owner_display_label(user: User) -> str:
    name = (user.display_name or "").strip()
    return name or user.email


def resolve_owner_user(db: Session, user_id: str) -> User:
    uid = str(user_id or "").strip()
    if not uid:
        raise ValueError("El responsable debe ser un usuario de Kiril")
    user = (
        _scope_users(db.query(User))
        .filter(User.id == uid, User.deleted_at.is_(None), User.is_active == True)  # noqa: E712
        .first()
    )
    if not user:
        raise ValueError("Responsable: usuario no encontrado o inactivo")
    return user


def apply_owner_user_id(db: Session, entity: Any, owner_user_id: str | None) -> None:
    if not owner_user_id:
        entity.owner_user_id = None
        entity.owner = None
        return
    user = resolve_owner_user(db, owner_user_id)
    entity.owner_user_id = str(user.id)
    entity.owner = owner_display_label(user)


def _resolve_legacy_owner_text(db: Session, data: dict[str, Any]) -> None:
    if data.get("owner_user_id"):
        return
    text = str(data.get("owner") or "").strip()
    if not text:
        return
    from sqlalchemy import func

    user = (
        _scope_users(db.query(User))
        .filter(User.deleted_at.is_(None), User.is_active == True)  # noqa: E712
        .filter(func.lower(User.email) == text.lower())
        .first()
    )
    if user:
        data["owner_user_id"] = str(user.id)


def apply_owner_from_payload(db: Session, entity: Any, data: dict[str, Any]) -> None:
    _resolve_legacy_owner_text(db, data)
    if "owner_user_id" in data:
        apply_owner_user_id(db, entity, data.get("owner_user_id"))
        return
    if "owner" in data and data.get("owner") is not None:
        raise ValueError(
            "El responsable debe ser un usuario de Kiril (owner_user_id o email en import)"
        )


def owner_user_id_out(entity: Any) -> str | None:
    uid = getattr(entity, "owner_user_id", None)
    return str(uid) if uid else None


def backfill_owner_user_links(db: Session) -> int:
    """Enlaza owner texto = email con users.id (agentes y capacidades existentes)."""
    from sqlalchemy import func

    from app.models.agent import Agent
    from app.models.skill import Skill

    updated = 0
    for model in (Agent, Skill):
        rows = (
            db.query(model)
            .filter(model.owner_user_id.is_(None), model.owner.isnot(None))  # type: ignore[attr-defined]
            .all()
        )
        for row in rows:
            text = str(row.owner or "").strip()
            if not text:
                continue
            user = (
                _scope_users(db.query(User))
                .filter(User.deleted_at.is_(None), User.is_active == True)  # noqa: E712
                .filter(func.lower(User.email) == text.lower())
                .first()
            )
            if not user:
                continue
            row.owner_user_id = str(user.id)
            row.owner = owner_display_label(user)
            updated += 1
    return updated
