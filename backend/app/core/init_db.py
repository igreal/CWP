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
    """Sincroniza catálogo de permisos y datos de sistema de cada empresa.

    El esquema lo gestiona Alembic (entrypoint). Multiempresa: el catálogo de permisos,
    las tarifas y los proveedores de IA son de plataforma; los roles de sistema y sus
    grants se garantizan en cada empresa.
    """
    from app.core.tenancy import system_scope, tenant_scope
    from app.services.tenant_service import all_tenants, ensure_default_tenant

    with system_scope():
        db = SessionLocal()
        try:
            ensure_permissions_catalog(db)
            ensure_default_tenant(db)
            tenant_ids = [str(t.id) for t in all_tenants(db)]
            from app.services.llm.llm_usage_service import ensure_default_llm_prices

            priced = ensure_default_llm_prices(db)
            if priced:
                db.commit()
                logger.info("Tarifas LLM semilla creadas", extra_data={"count": priced})
            from app.services.plan_service import ensure_default_plans

            ensure_default_plans(db)
            try:
                from app.services.llm.llm_router import ensure_platform_providers

                ensure_platform_providers(db)
            except ImportError:  # pragma: no cover
                pass
        finally:
            db.close()

    for tid in tenant_ids:
        with tenant_scope(tid):
            db = SessionLocal()
            try:
                ensure_system_roles_permissions(db)
                ensure_system_role_mcp_grants(db)
                from app.services.owner_user_service import backfill_owner_user_links

                linked = backfill_owner_user_links(db)
                if linked:
                    db.commit()
                    logger.info("Responsables enlazados por email", extra_data={"count": linked})
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                logger.warning("init_db: fallo en empresa", extra_data={"tenant_id": tid, "error": str(exc)})
            finally:
                db.close()

    db = SessionLocal()
    try:
        admin_user = db.query(User).filter(User.is_superadmin.is_(True), User.deleted_at.is_(None)).first()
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
