#!/usr/bin/env python3
"""Usuario inicial Kiril — único superadmin de plataforma."""
from __future__ import annotations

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
    "email": "kiril@aliseda.com",
    "first_name": "Kiril",
    "last_name": "Aliseda",
    "password": "K1r1lAl1s3da2026#",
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
        user.role_id = role.id
        user.hashed_password = hashed_password
        user.first_name = spec["first_name"]
        user.last_name = spec["last_name"]
        user.is_superadmin = True
        user.is_active = True
        user.is_verified = True
        return "updated"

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
    main()
