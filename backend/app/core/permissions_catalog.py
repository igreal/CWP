"""Catálogo de permisos: alta idempotente en BD."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.kiril_permissions import LEGACY_PROMOTE_USERS, PERMISSIONS_SEED
from app.core.logger import get_logger
from app.models.permission import Permission

logger = get_logger(__name__)


def permissions_seed_rows() -> list[dict]:
    return list(PERMISSIONS_SEED)


def ensure_permissions_catalog(db: Session) -> dict[str, Permission]:
    permissions: dict[str, Permission] = {}
    created_names: list[str] = []

    for perm_data in permissions_seed_rows():
        name = perm_data["name"]
        perm = db.query(Permission).filter(Permission.name == name).first()
        if not perm:
            perm = Permission(name=name, description=perm_data.get("description"))
            db.add(perm)
            db.flush()
            created_names.append(name)
        permissions[name] = perm

    if created_names:
        db.commit()
        logger.info(
            "Permisos de catálogo sincronizados",
            extra_data={"created_count": len(created_names), "sample": created_names[:5]},
        )

    return permissions
