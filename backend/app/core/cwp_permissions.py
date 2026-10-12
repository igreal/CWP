"""Permisos granulares de la plataforma CWP."""

from app.core.page_permissions import (
    ASSIGNABLE_PAGE_VIEW_PERMISSION_NAMES,
    build_page_permissions_seed,
    expand_page_permission_names as expand_page_names_from_pages,
)

VIEW_PLATFORM_USERS = "VIEW_PLATFORM_USERS"
EDIT_PLATFORM_USERS = "EDIT_PLATFORM_USERS"
VIEW_PLATFORM_ROLES = "VIEW_PLATFORM_ROLES"
EDIT_PLATFORM_ROLES = "EDIT_PLATFORM_ROLES"

# CWP Spider: no los tiene ningún rol de sistema; se asignan a mano (p. ej. al DPO) y se auditan.
DISCOVERY_CONTENT = "DISCOVERY_CONTENT"
DISCOVERY_REIDENTIFY = "DISCOVERY_REIDENTIFY"

LEGACY_MANAGE_USERS = "MANAGE_USERS"
LEGACY_MANAGE_ROLES = "MANAGE_ROLES"
LEGACY_PROMOTE_USERS = "PROMOTE_USERS"

SUPERADMIN_EXCLUSIVE_ASSIGNMENT_PERMISSION_NAMES = frozenset({LEGACY_PROMOTE_USERS})
ROLE_API_ASSIGNMENT_DENYLIST = SUPERADMIN_EXCLUSIVE_ASSIGNMENT_PERMISSION_NAMES

SYSTEM_USER_ROLE_SEED_VIEW_NAMES = frozenset(ASSIGNABLE_PAGE_VIEW_PERMISSION_NAMES)

PERMISSIONS_SEED = [
    {"name": VIEW_PLATFORM_USERS, "description": "Ver usuarios de la plataforma"},
    {"name": EDIT_PLATFORM_USERS, "description": "Gestionar usuarios de la plataforma"},
    {"name": VIEW_PLATFORM_ROLES, "description": "Ver roles y permisos"},
    {"name": EDIT_PLATFORM_ROLES, "description": "Gestionar roles y permisos"},
    {"name": LEGACY_PROMOTE_USERS, "description": "Promover usuarios a superadmin (solo super_admin)"},
    {"name": DISCOVERY_CONTENT, "description": "Spider: ver muestras de contenido de las campañas (auditado)"},
    {"name": DISCOVERY_REIDENTIFY, "description": "Spider: deshacer un seudónimo (auditado)"},
    *build_page_permissions_seed(),
]

LEGACY_TO_PLATFORM_EXPAND = {
    LEGACY_MANAGE_USERS: [VIEW_PLATFORM_USERS, EDIT_PLATFORM_USERS],
    LEGACY_MANAGE_ROLES: [VIEW_PLATFORM_ROLES, EDIT_PLATFORM_ROLES],
}


def expand_permission_names(names: set[str]) -> set[str]:
    out = set(names)
    for legacy, expanded in LEGACY_TO_PLATFORM_EXPAND.items():
        if legacy in names:
            out.update(expanded)
    out.update(expand_page_names_from_pages(names))
    return out


def role_has_any_permission(permission_names: set[str], required: list[str]) -> bool:
    expanded = expand_permission_names(permission_names)
    return any(r in expanded for r in required)
