"""Empresas: resolución por petición, alta, membresías y datos de arranque por empresa."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.core.tenancy import system_scope, tenant_scope
from app.models.tenant import (
    TENANT_ACTIVE,
    TENANT_TRIAL,
    TENANT_USABLE,
    Plan,
    Tenant,
    TenantMembership,
)

logger = get_logger(__name__)

SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,61}[a-z0-9])?$")


@dataclass(frozen=True)
class TenantRef:
    id: str
    slug: str
    name: str
    status: str

    @property
    def usable(self) -> bool:
        return self.status in TENANT_USABLE


_cache: dict[str, tuple[float, Optional[TenantRef]]] = {}
_CACHE_TTL = 30.0


def invalidate_tenant_cache(slug: str | None = None) -> None:
    if slug:
        _cache.pop(slug, None)
    else:
        _cache.clear()


def reserved_subdomains() -> set[str]:
    return {s.strip().lower() for s in settings.CWP_RESERVED_SUBDOMAINS.split(",") if s.strip()}


def validate_slug(slug: str) -> str:
    s = (slug or "").strip().lower()
    if not SLUG_RE.match(s) or "--" in s:
        raise ValueError("El identificador debe tener 3-63 caracteres: letras minúsculas, números y guiones.")
    if len(s) < 3:
        raise ValueError("El identificador debe tener al menos 3 caracteres.")
    if s in reserved_subdomains():
        raise ValueError("Ese identificador está reservado.")
    return s


def get_tenant_ref(db: Session, slug: str) -> Optional[TenantRef]:
    now = time.monotonic()
    hit = _cache.get(slug)
    if hit and now - hit[0] < _CACHE_TTL:
        return hit[1]
    t = db.query(Tenant).filter(Tenant.slug == slug).first()
    ref = TenantRef(str(t.id), t.slug, t.name, t.status) if t else None
    _cache[slug] = (now, ref)
    return ref


def slug_from_host(host: str | None) -> tuple[Optional[str], bool]:
    """(slug, es_dominio_de_plataforma). Sin CWP_BASE_DOMAIN → (None, False)."""
    # El dominio puede llevar puerto (instalación local: «localhost:5180»); el Host se compara sin él.
    base = (settings.CWP_BASE_DOMAIN or "").strip().lower().lstrip(".").split(":")[0]
    if not base or not host:
        return None, False
    h = host.split(":")[0].strip().lower().rstrip(".")
    if h == base:
        return None, True
    if h.endswith("." + base):
        sub = h[: -(len(base) + 1)]
        if "." in sub:
            return None, False
        if sub in reserved_subdomains():
            return None, True
        return sub, True
    return None, False


def _scheme() -> str:
    return "https" if settings.ENVIRONMENT == "production" or settings.PLATFORM_BASE_URL.startswith("https") else "http"


def tenant_url(slug: str, path: str = "/app") -> str:
    base = (settings.CWP_BASE_DOMAIN or "").strip().lstrip(".")
    if base:
        return f"{_scheme()}://{slug}.{base}{path}"
    return f"{settings.frontend_base_url}{path}"


def platform_url(path: str = "/") -> str:
    base = (settings.PLATFORM_BASE_URL or "").rstrip("/")
    if not base:
        dom = (settings.CWP_BASE_DOMAIN or "").strip().lstrip(".")
        base = f"{_scheme()}://{dom}" if dom else settings.frontend_base_url
    return f"{base}{path}"


# ─────────────────────────── membresías ───────────────────────────


def membership(db: Session, user_id: str, tenant_id: str) -> Optional[TenantMembership]:
    return (
        db.query(TenantMembership)
        .filter(TenantMembership.user_id == str(user_id), TenantMembership.tenant_id == str(tenant_id))
        .first()
    )


def user_tenants(db: Session, user_id: str) -> list[Tenant]:
    return (
        db.query(Tenant)
        .join(TenantMembership, TenantMembership.tenant_id == Tenant.id)
        .filter(TenantMembership.user_id == str(user_id), TenantMembership.is_active.is_(True))
        .order_by(Tenant.name)
        .all()
    )


def tenant_member_ids_subquery(tenant_id: str):
    from sqlalchemy import select

    return select(TenantMembership.user_id).where(
        TenantMembership.tenant_id == str(tenant_id), TenantMembership.is_active.is_(True)
    )


# ─────────────────────────── arranque por empresa ───────────────────────────


def bootstrap_tenant(db: Session, tenant: Tenant) -> None:
    """Roles de sistema, permisos por rol y grants MCP de sistema de una empresa."""
    from app.core.system_role_mcp_grants import ensure_system_role_mcp_grants
    from app.core.system_role_permissions import ensure_system_roles_permissions

    from app.services.department_service import ensure_default_department

    with tenant_scope(str(tenant.id)):
        ensure_system_roles_permissions(db)
        ensure_system_role_mcp_grants(db)
        ensure_default_department(db, str(tenant.id))


def ensure_default_tenant(db: Session) -> Optional[Tenant]:
    """Instalaciones de una empresa: garantiza la empresa por defecto."""
    slug = (settings.CWP_DEFAULT_TENANT or "").strip().lower()
    if not slug:
        return None
    t = db.query(Tenant).filter(Tenant.slug == slug).first()
    if t is None:
        t = Tenant(slug=slug, name=(getattr(settings, "CWP_ORG_NAME", "") or "Cognition Workers"),
                   status=TENANT_ACTIVE, settings={"storage_prefix": ""})
        db.add(t)
        db.commit()
        db.refresh(t)
        invalidate_tenant_cache(slug)
        logger.info("Empresa por defecto creada", extra_data={"slug": slug})
    try:
        from app.services.department_service import default_department, ensure_default_department

        with tenant_scope(str(t.id)):
            if default_department(db) is None:
                ensure_default_department(db, str(t.id))
                db.commit()
    except Exception as exc:  # noqa: BLE001 — BD sin migrar a 5.0
        db.rollback()
        logger.warning("Sin departamento por defecto", extra_data={"error": str(exc)})
    return t


def all_tenants(db: Session, *, usable_only: bool = False) -> list[Tenant]:
    q = db.query(Tenant)
    if usable_only:
        q = q.filter(Tenant.status.in_(TENANT_USABLE))
    return q.order_by(Tenant.created_at).all()


def create_tenant(
    db: Session,
    *,
    slug: str,
    name: str,
    plan: Optional[Plan] = None,
    status: str | None = None,
    owner_email: str | None = None,
    owner_password_hash: str | None = None,
    owner_first_name: str | None = None,
    owner_last_name: str | None = None,
) -> Tenant:
    """Crea empresa + roles de sistema + propietario (rol super_admin de la empresa)."""
    from app.models.role import Role
    from app.models.user import User

    slug = validate_slug(slug)
    if db.query(Tenant).filter(Tenant.slug == slug).first():
        raise ValueError("Ese identificador ya está en uso.")
    trial_days = plan.trial_days if plan else 14
    t = Tenant(
        slug=slug,
        name=name.strip()[:200] or slug,
        status=status or TENANT_TRIAL,
        plan_id=plan.id if plan else None,
        trial_ends_at=datetime.utcnow() + timedelta(days=trial_days) if (status or TENANT_TRIAL) == TENANT_TRIAL else None,
        settings={},
    )
    db.add(t)
    db.flush()
    t.settings = {"storage_prefix": f"t/{t.id}/"}
    bootstrap_tenant(db, t)
    if owner_email:
        email = owner_email.strip().lower()
        user = db.query(User).filter(User.email == email).first()
        with tenant_scope(str(t.id)):
            role = db.query(Role).filter(Role.name == "super_admin").first()
            if user is None:
                if not owner_password_hash:
                    raise ValueError("Falta la contraseña del propietario")
                user = User(email=email, hashed_password=owner_password_hash,
                            first_name=owner_first_name, last_name=owner_last_name,
                            is_active=True, is_verified=True, is_superadmin=False, locale="es")
                db.add(user)
                db.flush()
            from app.services.department_service import LEVEL_COMPANY_ADMIN, default_department

            dept = default_department(db)
            db.add(TenantMembership(tenant_id=t.id, user_id=user.id, role_id=role.id if role else None,
                                    is_owner=True, is_active=True, department_id=dept.id if dept else None,
                                    level=LEVEL_COMPANY_ADMIN))
            t.owner_user_id = user.id
    db.flush()
    invalidate_tenant_cache(slug)
    return t


def run_for_each_tenant(fn, *, usable_only: bool = True) -> None:
    """Ejecuta fn(db, tenant) dentro del contexto de cada empresa (procesos de plataforma)."""
    from app.core.database import SessionLocal

    with system_scope():
        db = SessionLocal()
        try:
            tenants = [(str(t.id), t.slug) for t in all_tenants(db, usable_only=usable_only)]
        finally:
            db.close()
    for tid, slug in tenants:
        with tenant_scope(tid):
            db = SessionLocal()
            try:
                fn(db, tid)
            except Exception as exc:  # noqa: BLE001 — una empresa no bloquea a las demás
                db.rollback()
                logger.warning("Fallo en proceso por empresa", extra_data={"tenant": slug, "error": str(exc)}, exc_info=exc)
            finally:
                db.close()


def scope_users(query):
    """Limita una consulta de User a los miembros de la empresa actual (si hay empresa)."""
    from app.core.tenancy import current_tenant_id
    from app.models.user import User

    tid = current_tenant_id()
    if not tid:
        return query
    return query.filter(User.id.in_(tenant_member_ids_subquery(tid)))


from contextlib import contextmanager as _contextmanager  # noqa: E402


@_contextmanager
def default_tenant_scope(slug: str | None = None):
    """Scripts de arranque: contexto de la empresa por defecto (o la indicada), creándola si falta."""
    from app.core.database import SessionLocal

    with system_scope():
        db = SessionLocal()
        try:
            if slug:
                t = db.query(Tenant).filter(Tenant.slug == slug.strip().lower()).first()
                if t is None:
                    raise SystemExit(f"No existe la empresa «{slug}»")
            else:
                t = ensure_default_tenant(db) or db.query(Tenant).order_by(Tenant.created_at).first()
                if t is None:
                    raise SystemExit("No hay ninguna empresa (define CWP_DEFAULT_TENANT)")
            tid = str(t.id)
        finally:
            db.close()
    with tenant_scope(tid):
        yield tid


def each_tenant_main(main) -> None:
    """Ejecuta main() una vez por empresa activa."""
    from app.core.database import SessionLocal

    with system_scope():
        db = SessionLocal()
        try:
            ensure_default_tenant(db)
            ids = [str(t.id) for t in all_tenants(db, usable_only=True)]
        finally:
            db.close()
    for tid in ids:
        with tenant_scope(tid):
            main()


_org_name_cache: dict[str, tuple[float, str]] = {}


def current_org_name() -> str:
    """Nombre de la organización para prompts y documentos (empresa actual)."""
    from app.core.database import SessionLocal
    from app.core.tenancy import current_tenant_id

    tid = current_tenant_id()
    if not tid:
        return settings.CWP_ORG_NAME
    hit = _org_name_cache.get(tid)
    if hit and time.monotonic() - hit[0] < 60:
        return hit[1]
    with system_scope():
        db = SessionLocal()
        try:
            t = db.get(Tenant, tid)
            name = ((t.settings or {}).get("org_name") or t.name) if t else settings.CWP_ORG_NAME
        finally:
            db.close()
    _org_name_cache[tid] = (time.monotonic(), name)
    return name
