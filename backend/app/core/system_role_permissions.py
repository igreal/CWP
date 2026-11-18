"""Permisos canónicos de roles de sistema."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.cwp_permissions import LEGACY_PROMOTE_USERS
from app.core.logger import get_logger
from app.core.page_permissions import (
    PAGE_PERMISSION_DEFS,
    page_edit_permission_name,
    page_view_permission_name,
)
from app.core.permissions_catalog import ensure_permissions_catalog
from app.models.permission import Permission
from app.models.role import Role
from app.models.role_permission import RolePermission

logger = get_logger(__name__)

SYSTEM_ROLE_SUPER_ADMIN = "super_admin"
SYSTEM_ROLE_ADMIN = "admin"
SYSTEM_ROLE_KEY_USER = "key_user"
SYSTEM_ROLE_OPERADOR = "operador"
SYSTEM_ROLE_AUDITOR = "auditor"
# Nombre persistido hasta la migración 007 / ensure al arrancar.
_LEGACY_ROLE_OPERADOR = "operador_npl"

SYSTEM_ROLE_DESCRIPTIONS = {
    SYSTEM_ROLE_SUPER_ADMIN: "Super administrador con todos los permisos",
    SYSTEM_ROLE_ADMIN: "Administrador de plataforma CWP",
    SYSTEM_ROLE_KEY_USER: "Key user — crea agentes, los asigna a su equipo y firma en 1ª línea",
    SYSTEM_ROLE_OPERADOR: "Operador — inbox y consulta al agente",
    SYSTEM_ROLE_AUDITOR: "Auditor — supervisión y audit trail (solo lectura)",
}


def _all_page_view() -> frozenset[str]:
    return frozenset(page_view_permission_name(p.view_id) for p in PAGE_PERMISSION_DEFS)


def _all_page_edit() -> frozenset[str]:
    return frozenset(page_edit_permission_name(p.view_id) for p in PAGE_PERMISSION_DEFS)


def system_role_permission_names(role_name: str) -> frozenset[str]:
    all_view = _all_page_view()
    all_edit = _all_page_edit()

    if role_name == SYSTEM_ROLE_SUPER_ADMIN:
        return frozenset(all_view | all_edit | {LEGACY_PROMOTE_USERS})
    if role_name == SYSTEM_ROLE_ADMIN:
        return frozenset(all_view | all_edit)
    if role_name == SYSTEM_ROLE_KEY_USER:
        # G17: crea agentes y los asigna a su equipo; supervisa ciclo de vida
        # y costes de su subárbol. Sin usuarios, config ni integraciones.
        view = {
            page_view_permission_name(v)
            for v in ("inbox", "organigrama", "procesos", "dashboard",
                      "ciclo-vida", "auditoria", "mensajeria",
                      "agentes", "capacidades", "mcps", "conocimiento")
        }
        edit = {
            page_edit_permission_name(v)
            for v in ("inbox", "ciclo-vida", "agentes", "capacidades", "conocimiento")
        }
        return frozenset(view | edit)
    if role_name == SYSTEM_ROLE_OPERADOR:
        return frozenset(
            {
                page_view_permission_name("inbox"),
                page_view_permission_name("organigrama"),
                page_view_permission_name("procesos"),
            }
        )
    if role_name == SYSTEM_ROLE_AUDITOR:
        return frozenset(
            {
                page_view_permission_name("dashboard"),
                page_view_permission_name("auditoria"),
                page_view_permission_name("mensajeria"),
                page_view_permission_name("organigrama"),
                page_view_permission_name("procesos"),
                page_view_permission_name("descubrimiento"),
                page_view_permission_name("transformacion"),
            }
        )
    return frozenset()


def _ensure_system_role(db: Session, role_name: str) -> Role:
    role = db.query(Role).filter(Role.name == role_name).first()
    if role:
        if not role.is_system:
            role.is_system = True
        return role
    role = Role(
        name=role_name,
        description=SYSTEM_ROLE_DESCRIPTIONS.get(role_name, role_name),
        is_system=True,
        is_active=True,
    )
    db.add(role)
    db.flush()
    return role


def reconcile_role_permissions(db: Session, role: Role, target_names: frozenset[str]) -> bool:
    name_to_perm = {
        p.name: p for p in db.query(Permission).filter(Permission.name.in_(target_names)).all()
    }
    target_ids = {name_to_perm[n].id for n in target_names if n in name_to_perm}
    current_rows = db.query(RolePermission).filter(RolePermission.role_id == role.id).all()
    current_ids = {row.permission_id for row in current_rows}
    changed = False

    for permission_id in target_ids - current_ids:
        db.add(RolePermission(role_id=role.id, permission_id=permission_id))
        changed = True

    for row in current_rows:
        if row.permission_id not in target_ids:
            db.delete(row)
            changed = True

    return changed


def _migrate_legacy_operador_role(db: Session) -> bool:
    """Renombra operador_npl → operador si aún existe la fila antigua."""
    legacy = db.query(Role).filter(Role.name == _LEGACY_ROLE_OPERADOR).first()
    if not legacy:
        return False
    current = db.query(Role).filter(Role.name == SYSTEM_ROLE_OPERADOR).first()
    if current:
        logger.warning(
            "Coexisten roles operador y operador_npl; no se fusionan automáticamente"
        )
        return False
    legacy.name = SYSTEM_ROLE_OPERADOR
    legacy.description = SYSTEM_ROLE_DESCRIPTIONS[SYSTEM_ROLE_OPERADOR]
    db.flush()
    return True


def ensure_system_roles_permissions(db: Session) -> None:
    ensure_permissions_catalog(db)
    renamed_operador = _migrate_legacy_operador_role(db)
    changed_roles: list[str] = []

    for role_name in (
        SYSTEM_ROLE_SUPER_ADMIN,
        SYSTEM_ROLE_ADMIN,
        SYSTEM_ROLE_OPERADOR,
        SYSTEM_ROLE_AUDITOR,
    ):
        role = _ensure_system_role(db, role_name)
        target = system_role_permission_names(role_name)
        if reconcile_role_permissions(db, role, target):
            changed_roles.append(role_name)

    if changed_roles or renamed_operador:
        db.commit()
        if changed_roles:
            logger.info("Permisos de roles sincronizados", extra_data={"roles": changed_roles})
        if renamed_operador:
            logger.info("Rol operador_npl renombrado a operador")
