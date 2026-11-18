from datetime import datetime, timezone
from typing import Optional, List
import uuid

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    require_platform_users_read,
    require_platform_users_write,
    require_platform_roles_read,
    require_platform_roles_write,
    require_superadmin_with_csrf,
    validate_uuid,
)
from app.core.mcp_access import (
    MCP_ACCESS_ALL,
    MCP_ACCESS_CUSTOM,
    access_allows_tool,
    normalize_access_level,
)
from app.core.mcp_governance import is_offered_to_model
from app.core.system_role_permissions import SYSTEM_ROLE_ADMIN, SYSTEM_ROLE_SUPER_ADMIN
from app.core.system_role_mcp_grants import RoleMcpGrantTarget, apply_role_mcp_grants
from app.core import cwp_permissions as kp
from app.core.page_permissions import with_implied_view_permissions
from app.core.security import get_password_hash, sanitize_text
from app.core.sql_compat import ci_like
from app.core.password_validator import validate_password_strength
from app.core.config import get_error_message, settings
from app.models.user import User
from app.models.role import Role
from app.models.permission import Permission
from app.models.role_permission import RolePermission
from app.models.mcp_server import McpServer
from app.schemas.user import UserAdminCreate, UserAdminUpdate, UserOut, UserDeactivate, UserPasswordReset
from app.schemas.role import RoleCreate, RoleUpdate, RoleOut
from app.schemas.permission import PermissionOut
from app.schemas.role_mcp_grant import (
    RoleMcpGrantItem,
    RoleMcpGrantsOut,
    RoleMcpGrantsUpdate,
    RoleMcpToolItem,
)
from app.schemas.knowledge import (
    RoleKnowledgeGrantItem,
    RoleKnowledgeGrantsOut,
    RoleKnowledgeGrantsUpdate,
)
from app.utils.user_helpers import build_user_out

router = APIRouter()


def _filter_assignable_permission_ids(db: Session, permission_ids: Optional[List[str]]) -> List[str]:
    if not permission_ids:
        return []
    perms = db.query(Permission).filter(Permission.id.in_(permission_ids)).all()
    assignable = [p for p in perms if p.name not in kp.ROLE_API_ASSIGNMENT_DENYLIST]
    implied_names = with_implied_view_permissions({p.name for p in assignable})
    implied_perms = db.query(Permission).filter(Permission.name.in_(implied_names)).all()
    return [str(p.id) for p in implied_perms if p.name not in kp.ROLE_API_ASSIGNMENT_DENYLIST]


def _build_role_out(role: Role, db: Session) -> RoleOut:
    perms = db.query(Permission).join(RolePermission, RolePermission.permission_id == Permission.id).filter(
        RolePermission.role_id == role.id
    ).all()
    return RoleOut(
        id=str(role.id),
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        is_active=role.is_active,
        permission_ids=[str(p.id) for p in perms],
        permission_names=[p.name for p in perms],
        created_at=role.created_at,
        updated_at=role.updated_at,
    )


def _role_has_mcp_admin_bypass(role: Role) -> bool:
    return role.name in (SYSTEM_ROLE_SUPER_ADMIN, SYSTEM_ROLE_ADMIN)


def _build_role_mcp_grants_out(db: Session, role: Role) -> RoleMcpGrantsOut:
    servers = db.query(McpServer).order_by(McpServer.name).all()
    admin_bypass = _role_has_mcp_admin_bypass(role)
    grant_by_server = {g.mcp_server_id: g for g in role.mcp_grants or []}
    granted_tool_ids = {tg.mcp_tool_id for tg in role.mcp_tool_grants or []}
    items: list[RoleMcpGrantItem] = []
    for server in servers:
        grant = grant_by_server.get(server.id)
        level = MCP_ACCESS_ALL if admin_bypass else normalize_access_level(
            grant.access_level if grant else None
        )
        tools = [
            RoleMcpToolItem(
                id=str(tool.id),
                name=tool.name,
                description=tool.description,
                allowed=access_allows_tool(
                    level, tool.id, granted_tool_ids, governance=tool.governance
                ),
                governance=tool.governance or "",
            )
            for tool in sorted(server.tools, key=lambda t: t.name)
            if is_offered_to_model(tool.governance)
        ]
        items.append(
            RoleMcpGrantItem(
                mcp_server_id=str(server.id),
                mcp_server_slug=server.slug,
                mcp_server_name=server.name,
                access_level=level,
                tools=tools,
            )
        )
    return RoleMcpGrantsOut(
        role_id=str(role.id),
        role_name=role.name,
        admin_bypass=admin_bypass,
        items=items,
    )


@router.get("/roles/{role_id}/mcp-grants", response_model=RoleMcpGrantsOut)
def get_role_mcp_grants(
    role_id: str,
    current_user: User = Depends(require_platform_roles_read),
    db: Session = Depends(get_db),
):
    validate_uuid(role_id)
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    return _build_role_mcp_grants_out(db, role)


@router.put("/roles/{role_id}/mcp-grants", response_model=RoleMcpGrantsOut)
def update_role_mcp_grants(
    role_id: str,
    data: RoleMcpGrantsUpdate,
    current_user: User = Depends(require_platform_roles_write),
    db: Session = Depends(get_db),
):
    validate_uuid(role_id)
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    if _role_has_mcp_admin_bypass(role):
        raise HTTPException(status_code=400, detail="Los roles admin y super_admin tienen bypass MCP")

    servers = db.query(McpServer).all()
    server_by_id = {str(s.id): s for s in servers}
    targets_by_slug: dict[str, RoleMcpGrantTarget] = {}

    for item in data.grants:
        validate_uuid(item.mcp_server_id, "mcp_server_id")
        server = server_by_id.get(item.mcp_server_id)
        if not server:
            raise HTTPException(status_code=400, detail=f"Servidor MCP no válido: {item.mcp_server_id}")
        level = normalize_access_level(item.access_level)

        tool_ids: set[str] = set()
        if level == MCP_ACCESS_CUSTOM:
            server_tool_ids = {str(t.id) for t in server.tools}
            for tool_id in item.tool_ids:
                validate_uuid(tool_id, "tool_id")
                if tool_id not in server_tool_ids:
                    raise HTTPException(
                        status_code=400,
                        detail=f"La tool {tool_id} no pertenece al servidor {server.slug}",
                    )
                tool_ids.add(tool_id)

        targets_by_slug[server.slug] = RoleMcpGrantTarget(access_level=level, tool_ids=tool_ids)

    apply_role_mcp_grants(db, role, targets_by_slug)
    role.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(role)
    return _build_role_mcp_grants_out(db, role)


def _build_role_knowledge_grants_out(db: Session, role: Role) -> RoleKnowledgeGrantsOut:
    from app.services.knowledge_area_service import role_knowledge_grants_out

    admin_bypass = _role_has_mcp_admin_bypass(role)
    return RoleKnowledgeGrantsOut(
        role_id=str(role.id),
        role_name=role.name,
        admin_bypass=admin_bypass,
        items=[
            RoleKnowledgeGrantItem(**item)
            for item in role_knowledge_grants_out(db, role, admin_bypass=admin_bypass)
        ],
    )


@router.get("/roles/{role_id}/knowledge-grants", response_model=RoleKnowledgeGrantsOut)
def get_role_knowledge_grants(
    role_id: str,
    current_user: User = Depends(require_platform_roles_read),
    db: Session = Depends(get_db),
):
    validate_uuid(role_id)
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    return _build_role_knowledge_grants_out(db, role)


@router.put("/roles/{role_id}/knowledge-grants", response_model=RoleKnowledgeGrantsOut)
def update_role_knowledge_grants(
    role_id: str,
    data: RoleKnowledgeGrantsUpdate,
    current_user: User = Depends(require_platform_roles_write),
    db: Session = Depends(get_db),
):
    validate_uuid(role_id)
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    if _role_has_mcp_admin_bypass(role):
        raise HTTPException(
            status_code=400, detail="Los roles admin y super_admin tienen bypass de conocimiento"
        )
    from app.services.knowledge_area_service import sync_role_knowledge_grants

    try:
        sync_role_knowledge_grants(db, role, [g.model_dump() for g in data.grants])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    role.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(role)
    return _build_role_knowledge_grants_out(db, role)


# ── Multiempresa: los usuarios son globales; cada empresa ve y gestiona a sus miembros ──

def _tenant_users_query(db: Session):
    from app.core.tenancy import current_tenant_id
    from app.services.tenant_service import tenant_member_ids_subquery

    q = db.query(User).filter(User.deleted_at.is_(None))
    tid = current_tenant_id()
    if tid:
        q = q.filter(User.id.in_(tenant_member_ids_subquery(tid)))
    return q


def _tenant_user_or_404(db: Session, user_id: str) -> User:
    user = _tenant_users_query(db).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return user


def _shared_with_other_tenants(db: Session, user: User) -> bool:
    from app.core.tenancy import current_tenant_id
    from app.models.tenant import TenantMembership

    tid = current_tenant_id()
    return (
        db.query(TenantMembership)
        .filter(TenantMembership.user_id == user.id, TenantMembership.tenant_id != tid)
        .first()
        is not None
    )


def _set_tenant_access(db: Session, current_user: User, user: User, active: bool) -> bool:
    """Activa/desactiva el acceso a ESTA empresa. Devuelve True si también cambió el usuario global."""
    from app.core.tenancy import current_tenant_id
    from app.services.tenant_service import membership

    tid = current_tenant_id()
    if tid:
        m = membership(db, user.id, tid)
        if m is not None:
            m.is_active = active
    if getattr(current_user, "is_superadmin", False) or not _shared_with_other_tenants(db, user):
        user.is_active = active
        return True
    return False


def _guard_global_change(db: Session, current_user: User, user: User, what: str) -> None:
    if getattr(current_user, "is_superadmin", False):
        return
    if user.is_superadmin or _shared_with_other_tenants(db, user):
        raise HTTPException(
            status_code=403,
            detail=f"No puedes cambiar {what} de un usuario que también pertenece a otras empresas",
        )


@router.get("/users", response_model=dict)
def list_users(
    q: Optional[str] = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    role_id: Optional[str] = None,
    is_active: Optional[bool] = None,
    current_user: User = Depends(require_platform_users_read),
    db: Session = Depends(get_db),
):
    query = _tenant_users_query(db)
    if q:
        q = sanitize_text(q, max_length=100)
        query = query.filter(
            or_(
                ci_like(User.email, f"%{q}%"),
                ci_like(User.first_name, f"%{q}%"),
                ci_like(User.last_name, f"%{q}%"),
            )
        )
    if role_id:
        validate_uuid(role_id, "role_id")
        query = query.filter(User.role_id == role_id)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)

    total = query.count()
    users = query.order_by(User.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    return {
        "items": [build_user_out(u, db) for u in users],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


@router.get("/users/{user_id}", response_model=UserOut)
def get_user(
    user_id: str,
    current_user: User = Depends(require_platform_users_read),
    db: Session = Depends(get_db),
):
    validate_uuid(user_id)
    user = _tenant_user_or_404(db, user_id)
    return build_user_out(user, db)


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(
    data: UserAdminCreate,
    current_user: User = Depends(require_platform_users_write),
    db: Session = Depends(get_db),
):
    validate_uuid(data.role_id, "role_id")
    email = data.email.lower().strip()
    role = db.query(Role).filter(Role.id == data.role_id, Role.is_active == True).first()
    if not role:
        raise HTTPException(status_code=400, detail="Rol no válido")
    from app.services.plan_service import LimitExceeded, check_can_add_user

    try:
        check_can_add_user(db)
    except LimitExceeded as exc:
        raise HTTPException(status_code=402, detail=str(exc)) from exc
    existing = db.query(User).filter(User.email == email).first()
    if existing is not None:
        # Usuario de la plataforma que ya existe (p. ej. en otra empresa): se le da acceso a esta.
        if _tenant_users_query(db).filter(User.id == existing.id).first() is not None:
            raise HTTPException(status_code=400, detail="El email ya está registrado en esta empresa")
        existing.role_id = data.role_id
        db.commit()
        db.refresh(existing)
        return build_user_out(existing, db)

    password = (data.password or "").strip()
    user = User(
        email=email,
        hashed_password=get_password_hash(password or str(uuid.uuid4())),
        first_name=data.first_name,
        last_name=data.last_name,
        role_id=data.role_id,
        locale=data.locale or "es",
        is_active=True,
        is_verified=not password,  # sin contraseña: se verifica al entrar por el enlace
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    if not password:
        _send_magic_invite(db, user)
    return build_user_out(user, db)


def _send_magic_invite(db: Session, user: User) -> bool:
    """Emite el magic link de invitación de un usuario de esta empresa. Devuelve si se envió."""
    from app.core.tenancy import current_tenant_id
    from app.services import magic_link as ml
    from app.services.mailer import send_magic_link
    from app.core.logger import get_logger

    log = get_logger(__name__)
    try:
        token = ml.create_token(str(user.id), current_tenant_id())
        return send_magic_link(db, user.email, ml.verify_url(token))
    except Exception as exc:  # noqa: BLE001
        log.warning("No se pudo enviar la invitación magic link", extra_data={"error": str(exc)[:200]})
        return False


@router.post("/users/{user_id}/magic-link", response_model=dict)
def resend_magic_link(
    user_id: str,
    current_user: User = Depends(require_platform_users_write),
    db: Session = Depends(get_db),
):
    """Reenvía el enlace de acceso (magic link) a un usuario de la empresa."""
    validate_uuid(user_id)
    user = _tenant_user_or_404(db, user_id)
    sent = _send_magic_invite(db, user)
    resp = {"status": "ok", "sent": sent}
    if not sent and settings.ENVIRONMENT != "production":
        from app.core.tenancy import current_tenant_id
        from app.services import magic_link as ml

        token = ml.create_token(str(user.id), current_tenant_id())
        resp["dev_link"] = ml.verify_url(token)
    return resp


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    data: UserAdminUpdate,
    current_user: User = Depends(require_platform_users_write),
    db: Session = Depends(get_db),
):
    validate_uuid(user_id)
    user = _tenant_user_or_404(db, user_id)

    if data.email is not None and data.email.lower().strip() != user.email:
        _guard_global_change(db, current_user, user, "el email")
        email = data.email.lower().strip()
        existing = db.query(User).filter(User.email == email, User.id != user_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="El email ya está registrado")
        user.email = email
    if data.first_name is not None:
        user.first_name = data.first_name
    if data.last_name is not None:
        user.last_name = data.last_name
    if data.role_id is not None:
        validate_uuid(data.role_id, "role_id")
        role = db.query(Role).filter(Role.id == data.role_id).first()
        if not role:
            raise HTTPException(status_code=400, detail="Rol no válido")
        user.role_id = data.role_id
    if data.is_active is not None:
        _set_tenant_access(db, current_user, user, data.is_active)
    if data.locale is not None:
        user.locale = data.locale
    if data.manager_id is not None:
        if data.manager_id:
            validate_uuid(data.manager_id, "manager_id")
            if data.manager_id == str(user.id):
                raise HTTPException(status_code=400, detail="Un usuario no puede ser su propio responsable")
            if not db.query(User).filter(User.id == data.manager_id).first():
                raise HTTPException(status_code=400, detail="Responsable no válido")
            user.manager_id = data.manager_id
        else:
            user.manager_id = None

    user.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)
    return build_user_out(user, db)


@router.post("/users/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(
    user_id: str,
    data: UserDeactivate,
    current_user: User = Depends(require_platform_users_write),
    db: Session = Depends(get_db),
):
    validate_uuid(user_id)
    user = _tenant_user_or_404(db, user_id)
    if not _set_tenant_access(db, current_user, user, False):
        db.commit()
        db.refresh(user)
        return build_user_out(user, db)
    user.disabled_at = datetime.now(timezone.utc)
    user.disabled_reason = data.reason
    user.disabled_by = current_user.id
    db.commit()
    db.refresh(user)
    return build_user_out(user, db)


@router.post("/users/{user_id}/reset-password", response_model=dict)
def reset_user_password(
    user_id: str,
    data: UserPasswordReset,
    current_user: User = Depends(require_platform_users_write),
    db: Session = Depends(get_db),
):
    validate_uuid(user_id)
    user = _tenant_user_or_404(db, user_id)
    _guard_global_change(db, current_user, user, "la contraseña")
    is_valid, errors = validate_password_strength(data.new_password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=get_error_message("; ".join(errors)))
    user.hashed_password = get_password_hash(data.new_password)
    user.password_reset_required = data.require_change_on_login
    db.commit()
    return {"status": "ok"}


@router.get("/roles", response_model=List[RoleOut])
def list_roles(
    current_user: User = Depends(require_platform_roles_read),
    db: Session = Depends(get_db),
):
    roles = db.query(Role).order_by(Role.name).all()
    return [_build_role_out(r, db) for r in roles]


@router.get("/roles/{role_id}", response_model=RoleOut)
def get_role(
    role_id: str,
    current_user: User = Depends(require_platform_roles_read),
    db: Session = Depends(get_db),
):
    validate_uuid(role_id)
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    return _build_role_out(role, db)


@router.post("/roles", response_model=RoleOut, status_code=201)
def create_role(
    data: RoleCreate,
    current_user: User = Depends(require_platform_roles_write),
    db: Session = Depends(get_db),
):
    if db.query(Role).filter(Role.name == data.name).first():
        raise HTTPException(status_code=400, detail="Ya existe un rol con ese nombre")
    role = Role(name=data.name, description=data.description, is_system=False, is_active=True)
    db.add(role)
    db.flush()
    perm_ids = _filter_assignable_permission_ids(db, data.permission_ids)
    for pid in perm_ids:
        db.add(RolePermission(role_id=role.id, permission_id=pid))
    db.commit()
    db.refresh(role)
    return _build_role_out(role, db)


@router.patch("/roles/{role_id}", response_model=RoleOut)
def update_role(
    role_id: str,
    data: RoleUpdate,
    current_user: User = Depends(require_platform_roles_write),
    db: Session = Depends(get_db),
):
    validate_uuid(role_id)
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    if role.is_system and data.name and data.name != role.name:
        raise HTTPException(status_code=400, detail="No se puede renombrar un rol de sistema")

    if data.name is not None:
        role.name = data.name
    if data.description is not None:
        role.description = data.description
    if data.is_active is not None:
        role.is_active = data.is_active
    if data.permission_ids is not None:
        db.query(RolePermission).filter(RolePermission.role_id == role.id).delete(synchronize_session=False)
        perm_ids = _filter_assignable_permission_ids(db, data.permission_ids)
        for pid in perm_ids:
            db.add(RolePermission(role_id=role.id, permission_id=pid))

    role.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(role)
    return _build_role_out(role, db)


@router.delete("/roles/{role_id}", status_code=204)
def delete_role(
    role_id: str,
    current_user: User = Depends(require_superadmin_with_csrf),
    db: Session = Depends(get_db),
):
    validate_uuid(role_id)
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    if role.is_system:
        raise HTTPException(status_code=400, detail="No se puede eliminar un rol de sistema")
    if db.query(User).filter(User.role_id == role_id).first():
        raise HTTPException(status_code=400, detail="El rol tiene usuarios asignados")
    db.query(RolePermission).filter(RolePermission.role_id == role_id).delete(synchronize_session=False)
    db.delete(role)
    db.commit()


@router.get("/permissions", response_model=List[PermissionOut])
def list_permissions(
    current_user: User = Depends(require_platform_roles_read),
    db: Session = Depends(get_db),
):
    perms = db.query(Permission).order_by(Permission.name).all()
    return [
        PermissionOut(id=str(p.id), name=p.name, description=p.description, created_at=p.created_at)
        for p in perms
        if p.name not in kp.ROLE_API_ASSIGNMENT_DENYLIST
    ]
