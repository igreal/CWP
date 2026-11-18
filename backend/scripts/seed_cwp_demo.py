#!/usr/bin/env python3
"""Usuario inicial CWP — único superadmin de plataforma.

Email y contraseña configurables con CWP_ADMIN_EMAIL / CWP_ADMIN_PASSWORD.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.database import SessionLocal
from app.core.security import get_password_hash
from app.core.system_role_permissions import (
    SYSTEM_ROLE_SUPER_ADMIN,
    ensure_system_roles_permissions,
)
from app.models.role import Role
from app.models.user import User

PLATFORM_SUPER_ADMIN = {
    "email": os.getenv("CWP_ADMIN_EMAIL", "admin@cognitionworkers.com"),
    "first_name": "Admin",
    "last_name": "CWP",
    "password": os.getenv("CWP_ADMIN_PASSWORD", "CwpAdmin2026#"),
    "role": SYSTEM_ROLE_SUPER_ADMIN,
}


def _ensure_platform_super_admin(db) -> str:
    spec = PLATFORM_SUPER_ADMIN
    email = spec["email"].lower()
    role = db.query(Role).filter(Role.name == spec["role"]).first()
    if not role:
        print(f"Rol no encontrado: {spec['role']}")
        return "error"

    hashed_password = get_password_hash(spec["password"])
    user = db.query(User).filter(User.email == email).first()
    if user:
        # Ya existe: se garantiza el rol, pero no se pisa la contraseña que haya cambiado.
        user.role_id = role.id
        user.is_superadmin = True
        user.is_active = True
        user.is_verified = True
        return "exists"

    db.add(
        User(
            email=email,
            hashed_password=hashed_password,
            first_name=spec["first_name"],
            last_name=spec["last_name"],
            role_id=role.id,
            is_superadmin=True,
            is_active=True,
            is_verified=True,
        )
    )
    return "created"


def main() -> None:
    db = SessionLocal()
    try:
        ensure_system_roles_permissions(db)
        super_admin_action = _ensure_platform_super_admin(db)
        db.commit()
        print(f"Super admin {PLATFORM_SUPER_ADMIN['email']}: {super_admin_action}")
    finally:
        db.close()


if __name__ == "__main__":
    from app.services.tenant_service import default_tenant_scope

    with default_tenant_scope():
        main()
