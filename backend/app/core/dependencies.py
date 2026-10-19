from fastapi import Depends, HTTPException, status, Request, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import List, Optional, Set
from uuid import UUID

from app.core.database import get_db
from app.core.security import verify_token, verify_csrf_token
from app.models.user import User
from app.models.role import Role
from app.utils.role_helpers import load_role_permissions
from app.core import cwp_permissions as kp

security = HTTPBearer(auto_error=False)


def validate_uuid(uuid_string: str, param_name: str = "ID") -> str:
    try:
        UUID(uuid_string)
        return uuid_string
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{param_name} inválido. Debe ser un UUID válido.",
        )


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    token = request.cookies.get("access_token")
    if not token and credentials:
        token = credentials.credentials

    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token no encontrado")

    payload = verify_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
        )

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuario desactivado")

    ensure_tenant_access(db, user, payload)
    apply_department_context(request, db, user)
    return user


def apply_department_context(request: Request, db: Session, user: User) -> None:
    """CWP 5.0: fija el departamento de la petición.

    El superadmin elige con la cabecera X-CWP-Department (o la cookie cwp_dept); el resto
    queda siempre en el departamento de su membresía.
    """
    from app.core.tenancy import set_current_department
    from app.services.department_service import resolve_request_department

    requested = request.headers.get("x-cwp-department") or request.cookies.get("cwp_dept")
    try:
        did = resolve_request_department(db, user, requested)
    except Exception:  # noqa: BLE001 — BD sin migrar a 5.0
        did = None
    set_current_department(did)
    try:
        request.state.department_id = did
    except Exception:  # noqa: BLE001
        pass


def ensure_tenant_access(db: Session, user: User, payload: dict | None = None) -> None:
    """La sesión debe ser de la empresa de la petición y el usuario, miembro de ella.

    El operador de la plataforma (users.is_superadmin) puede entrar en cualquier empresa.
    Sin empresa (dominio raíz) solo entra el operador de la plataforma.
    """
    from app.core.tenancy import current_tenant_id
    from app.services.tenant_service import membership

    tid = current_tenant_id()
    operator = bool(getattr(user, "is_superadmin", False))
    if not tid:
        if not operator:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Entra desde la dirección de tu empresa")
        return
    token_tid = (payload or {}).get("tid")
    if token_tid and str(token_tid) != str(tid) and not operator:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="La sesión es de otra empresa")
    if operator:
        return
    m = membership(db, user.id, tid)
    if m is None or not m.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No perteneces a esta empresa")


def require_platform_operator(current_user: User = Depends(get_current_user)) -> User:
    """Solo el operador de la plataforma (superadmin global), no los administradores de empresa."""
    if not getattr(current_user, "is_superadmin", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo el operador de la plataforma")
    return current_user



def _is_platform_superadmin(db: Session, current_user: User) -> bool:
    if getattr(current_user, "is_superadmin", False):
        return True
    if not current_user.role_id:
        return False
    role = db.query(Role).filter(Role.id == current_user.role_id).first()
    return bool(role and role.name == "super_admin")


def _is_platform_admin(db: Session, current_user: User) -> bool:
    if _is_platform_superadmin(db, current_user):
        return True
    if not current_user.role_id:
        return False
    role = db.query(Role).filter(Role.id == current_user.role_id).first()
    return bool(role and role.name == "admin")


def is_platform_admin(db: Session, current_user: User) -> bool:
    return _is_platform_admin(db, current_user)


def _user_permission_names(db: Session, current_user: User) -> Set[str]:
    if not current_user.role_id:
        return set()
    role = db.query(Role).filter(Role.id == current_user.role_id).first()
    if not role:
        return set()
    permissions = load_role_permissions(role, db)
    return {p.name for p in permissions}


def _role_has_permission(db: Session, current_user: User, permission_name: str) -> bool:
    if _is_platform_superadmin(db, current_user):
        return True
    names = kp.expand_permission_names(_user_permission_names(db, current_user))
    return permission_name in names or kp.role_has_any_permission(names, [permission_name])


def _role_has_any_permission(db: Session, current_user: User, permission_names: List[str]) -> bool:
    if _is_platform_superadmin(db, current_user):
        return True
    names = _user_permission_names(db, current_user)
    return kp.role_has_any_permission(names, permission_names)


def require_permission(permission_name: str):
    def permission_checker(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if not _role_has_permission(db, current_user, permission_name):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"No tienes permiso: {permission_name}",
            )
        return current_user

    return permission_checker


def require_any_permission(permission_names: List[str]):
    def permission_checker(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if not _role_has_any_permission(db, current_user, permission_names):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes los permisos necesarios",
            )
        return current_user

    return permission_checker


def require_any_permission_with_csrf(permission_names: List[str]):
    def combined_checker(
        current_user: User = Depends(verify_csrf),
        db: Session = Depends(get_db),
    ) -> User:
        if not _role_has_any_permission(db, current_user, permission_names):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes los permisos necesarios",
            )
        return current_user

    return combined_checker


async def verify_csrf(
    request: Request,
    current_user: User = Depends(get_current_user),
    x_csrf_token: Optional[str] = Header(None, alias="X-CSRF-Token"),
) -> User:
    if request.method in ["POST", "PUT", "DELETE", "PATCH"]:
        if not x_csrf_token:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token CSRF requerido")
        csrf_cookie_token = request.cookies.get("csrf_token")
        if not verify_csrf_token(x_csrf_token, current_user.id, csrf_cookie_token):
            from app.core.logger import get_logger

            get_logger(__name__).warning(
                "CSRF rechazado",
                extra_data={
                    "user_id": current_user.id,
                    "path": request.url.path,
                    "has_cookie": bool(csrf_cookie_token),
                },
            )
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token CSRF inválido")
    return current_user


def require_permission_with_csrf(permission_name: str):
    def combined_checker(
        current_user: User = Depends(verify_csrf),
        db: Session = Depends(get_db),
    ) -> User:
        if not _role_has_permission(db, current_user, permission_name):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"No tienes permiso: {permission_name}",
            )
        return current_user

    return combined_checker


require_platform_users_read = require_any_permission(
    [kp.VIEW_PLATFORM_USERS, kp.EDIT_PLATFORM_USERS]
)
require_platform_users_write = require_any_permission_with_csrf([kp.EDIT_PLATFORM_USERS])
require_platform_roles_read = require_any_permission(
    [kp.VIEW_PLATFORM_ROLES, kp.EDIT_PLATFORM_ROLES]
)
require_platform_roles_write = require_any_permission_with_csrf([kp.EDIT_PLATFORM_ROLES])


def require_page_view(view_id: str):
    from app.core.page_permissions import role_has_page_access

    def permission_checker(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if _is_platform_superadmin(db, current_user):
            return current_user
        names = _user_permission_names(db, current_user)
        if not role_has_page_access(names, view_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permiso para ver esta sección",
            )
        return current_user

    return permission_checker


def require_any_page_view(view_ids: List[str]):
    from app.core.page_permissions import role_has_page_access

    def permission_checker(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if _is_platform_superadmin(db, current_user):
            return current_user
        names = _user_permission_names(db, current_user)
        if any(role_has_page_access(names, view_id) for view_id in view_ids):
            return current_user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para ver esta sección",
        )

    return permission_checker


def require_page_edit(view_id: str):
    from app.core.page_permissions import role_has_page_edit

    def permission_checker(
        current_user: User = Depends(verify_csrf),
        db: Session = Depends(get_db),
    ) -> User:
        if _is_platform_superadmin(db, current_user):
            return current_user
        names = _user_permission_names(db, current_user)
        if not role_has_page_edit(names, view_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permiso para editar esta sección",
            )
        return current_user

    return permission_checker


def require_superadmin(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    if not _is_platform_superadmin(db, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta acción requiere permisos de superadministrador",
        )
    return current_user


async def require_superadmin_with_csrf(
    current_user: User = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> User:
    if not _is_platform_superadmin(db, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta acción requiere permisos de superadministrador",
        )
    return current_user


async def require_platform_operator_with_csrf(current_user: User = Depends(verify_csrf)) -> User:
    if not getattr(current_user, "is_superadmin", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo el operador de la plataforma")
    return current_user
