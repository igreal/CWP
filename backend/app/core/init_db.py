from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.user import User
from app.models.role import Role
from app.core.security import generate_setup_token, store_setup_token, get_setup_token, anonymize_email
from app.core.config import settings
from app.core.logger import get_logger
from app.core.permissions_catalog import ensure_permissions_catalog
from app.core.system_role_permissions import ensure_system_roles_permissions
from app.core.system_role_mcp_grants import ensure_system_role_mcp_grants

logger = get_logger(__name__)


async def init_db():
    """Sincroniza catálogo de permisos. El esquema lo gestiona Alembic (entrypoint)."""
    db = SessionLocal()
    try:
        ensure_permissions_catalog(db)
        ensure_system_roles_permissions(db)
        ensure_system_role_mcp_grants(db)

        from app.services.owner_user_service import backfill_owner_user_links
        from app.services.llm.llm_usage_service import ensure_default_llm_prices

        linked = backfill_owner_user_links(db)
        if linked:
            db.commit()
            logger.info("Responsables enlazados por email", extra_data={"count": linked})

        priced = ensure_default_llm_prices(db)
        if priced:
            db.commit()
            logger.info("Tarifas LLM semilla creadas", extra_data={"count": priced})

        admin_role = db.query(Role).filter(Role.name == "super_admin").first()
        if admin_role:
            admin_user = db.query(User).filter(User.role_id == admin_role.id).first()
            if admin_user:
                logger.info(
                    "Administrador ya existe",
                    extra_data={"admin_email": anonymize_email(admin_user.email)},
                )
                return

        setup_token = get_setup_token()
        if not setup_token:
            setup_token = generate_setup_token()
            store_setup_token(setup_token)
            logger.info(
                "Token de setup generado — GET /api/auth/setup-token",
                extra_data={"hint": "Registrar primer admin con X-Setup-Token"},
            )
    finally:
        db.close()
