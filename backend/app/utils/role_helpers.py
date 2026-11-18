"""Helpers de roles y payload de acceso para el frontend."""
from __future__ import annotations

from typing import Any, Dict, List, Set

from sqlalchemy.orm import Session

from app.core import cwp_permissions as kp
from app.core.page_permissions import tabs_from_page_permission_names
from app.models.permission import Permission
from app.models.role import Role
from app.models.role_permission import RolePermission
from app.models.user import User

CWP_TABS_ALL = [
    "inbox",
    "dashboard",
    "ciclo-vida",
    "auditoria",
    "agentes",
    "capacidades",
    "mcps",
    "conocimiento",
    "usuarios",
    "gobierno",
    "config",
]


def load_role_permissions(role: Role, db: Session) -> List[Permission]:
    if role.permissions:
        return role.permissions
    role_permissions = db.query(RolePermission).filter(RolePermission.role_id == role.id).all()
    permission_ids = [rp.permission_id for rp in role_permissions]
    if not permission_ids:
        return []
    return db.query(Permission).filter(Permission.id.in_(permission_ids)).all()


def has_admin_users(db: Session) -> bool:
    """¿Existe ya algún administrador en la plataforma?

    CWP10 (instalación limpia): el superadmin de plataforma existe aunque todavía
    no haya ninguna empresa; los admin por rol se comprueban por membresía, en
    system_scope, porque los roles viven por empresa.
    """
    from app.core.tenancy import system_scope
    from app.models.tenant import TenantMembership

    with system_scope():
        if db.query(User).filter(User.is_superadmin.is_(True)).first() is not None:
            return True
        admin_roles = db.query(Role).filter(Role.name.in_(["super_admin", "admin"])).all()
        if not admin_roles:
            return False
        return (
            db.query(TenantMembership)
            .filter(
                TenantMembership.role_id.in_([r.id for r in admin_roles]),
                TenantMembership.is_active.is_(True),
            )
            .first()
            is not None
        )


def _is_superadmin_user(user: User, db: Session) -> bool:
    if user.is_superadmin:
        return True
    if user.role_id:
        role = db.query(Role).filter(Role.id == user.role_id).first()
        if role and role.name == "super_admin":
            return True
    return False


def _permission_names_for_user(user: User, db: Session) -> Set[str]:
    if not user.role_id:
        return set()
    role = db.query(Role).filter(Role.id == user.role_id).first()
    if not role:
        return set()
    perms = load_role_permissions(role, db)
    return {p.name for p in perms}


def build_tabs_permitidas(user: User, db: Session) -> List[str]:
    if _is_superadmin_user(user, db):
        return list(CWP_TABS_ALL)
    names = _permission_names_for_user(user, db)
    if not names:
        return ["inbox"]
    tabs = tabs_from_page_permission_names(names)
    return tabs if tabs else ["inbox"]


def build_permiso_flags(permissions: List[Permission], is_superadmin: bool) -> Dict[str, bool]:
    if is_superadmin:
        return {
            "admin": True,
            "manage_users": True,
            "manage_roles": True,
            "view_dashboard": True,
        }
    names = kp.expand_permission_names({p.name for p in permissions})
    return {
        "admin": kp.role_has_any_permission(
            names, [kp.EDIT_PLATFORM_USERS, kp.VIEW_PLATFORM_USERS]
        ),
        "manage_users": kp.role_has_any_permission(names, [kp.EDIT_PLATFORM_USERS]),
        "manage_roles": kp.role_has_any_permission(names, [kp.EDIT_PLATFORM_ROLES]),
        "view_dashboard": kp.role_has_any_permission(
            names, ["VIEW_PAGE_DASHBOARD", "EDIT_PAGE_DASHBOARD"]
        ),
    }


def build_access_payload(user: User, db: Session) -> Dict[str, Any]:
    is_super = _is_superadmin_user(user, db)
    role = db.query(Role).filter(Role.id == user.role_id).first() if user.role_id else None
    permissions = load_role_permissions(role, db) if role else []
    raw_names = {p.name for p in permissions}
    return {
        "permisos": build_permiso_flags(permissions, is_super),
        "tabs_permitidas": build_tabs_permitidas(user, db),
        "permission_names": sorted(kp.expand_permission_names(raw_names)),
    }
