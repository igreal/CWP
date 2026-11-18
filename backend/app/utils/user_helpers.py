"""
Funciones helper para operaciones comunes con usuarios.
Elimina duplicación de código en la construcción de UserOut.
"""
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.role import Role
from app.schemas.user import UserOut
from app.utils.role_helpers import load_role_permissions


def build_user_out(user: User, db: Session) -> UserOut:
    """
    Construye un objeto UserOut a partir de un modelo User.
    Centraliza la lógica de construcción para evitar duplicación.
    """
    role = db.query(Role).filter(Role.id == user.role_id).first()

    permission_names: list[str] = []
    if role:
        permissions = load_role_permissions(role, db)
        permission_names = [p.name for p in permissions]

    return UserOut(
        id=str(user.id),
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        display_name=user.display_name,
        role_id=str(user.role_id),
        role_name=role.name if role else None,
        is_superadmin=bool(user.is_superadmin) or (role.name == "super_admin" if role else False),
        is_platform_admin=bool(user.is_superadmin)
        or (role.name in ("super_admin", "admin") if role else False),
        is_platform_operator=bool(user.is_superadmin),
        permissions=permission_names,
        is_active=user.is_active,
        is_verified=user.is_verified,
        locale=user.locale,
        avatar_url=user.avatar_url,
        bio=user.bio,
        background_image=user.background_image,
        password_reset_required=user.password_reset_required,
        created_at=user.created_at,
        last_login_at=user.last_login_at
    )

