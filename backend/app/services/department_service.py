"""CWP 5.0 · departamentos: alta, identidad visual, pertenencia y contexto por petición.

Reglas:
- Entre empresas no hay visibilidad (tenancy). Entre departamentos de una empresa solo se
  comparte el conocimiento general (department_id NULL).
- Cada persona pertenece a un único departamento (membresía). Solo el operador de la
  plataforma (superadmin) cambia de empresa y de departamento.
- Niveles: company_admin (conocimiento general y usuarios de la empresa), dept_admin
  (agentes de su departamento) y user.
"""
from __future__ import annotations

import base64
import re
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.core.tenancy import (
    current_department_id,
    current_tenant_id,
    invalidate_department_cache,
    require_tenant_id,
    system_scope,
    tenant_scope,
)
from app.models.department import DEFAULT_DEPARTMENT_COLOR, Department
from app.models.tenant import Tenant, TenantMembership

logger = get_logger(__name__)

LEVEL_COMPANY_ADMIN = "company_admin"
LEVEL_DEPT_ADMIN = "dept_admin"
LEVEL_USER = "user"
LEVELS = (LEVEL_COMPANY_ADMIN, LEVEL_DEPT_ADMIN, LEVEL_USER)

COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
LOGO_MAX_BYTES = 512 * 1024
LOGO_TYPES = {"image/png", "image/svg+xml", "image/jpeg", "image/webp"}


class DepartmentError(ValueError):
    pass


# ─────────────────────────── validación ───────────────────────────


def validate_color(color: Optional[str]) -> str:
    c = (color or "").strip()
    if not c:
        return DEFAULT_DEPARTMENT_COLOR
    if not COLOR_RE.match(c):
        raise DepartmentError("El color debe tener el formato #RRGGBB")
    return c.upper()


def validate_dept_slug(slug: str) -> str:
    s = (slug or "").strip().lower()
    if not SLUG_RE.match(s):
        raise DepartmentError("Identificador de departamento no válido (letras minúsculas, números y guiones)")
    return s


def validate_logo(data_url: Optional[str]) -> Optional[str]:
    """Acepta un data URL (png, svg, jpeg, webp) de hasta 512 KB. Vacío = sin logo."""
    if not data_url:
        return None
    m = re.match(r"^data:([a-z+/]+);base64,([A-Za-z0-9+/=\s]+)$", data_url.strip())
    if not m or m.group(1) not in LOGO_TYPES:
        raise DepartmentError("El logo debe ser una imagen PNG, SVG, JPEG o WebP")
    try:
        raw = base64.b64decode(m.group(2), validate=False)
    except Exception as exc:  # noqa: BLE001
        raise DepartmentError("Logo con codificación no válida") from exc
    if len(raw) > LOGO_MAX_BYTES:
        raise DepartmentError("El logo no puede superar 512 KB")
    if m.group(1) == "image/svg+xml" and re.search(rb"<script|on\w+\s*=|javascript:", raw, re.I):
        raise DepartmentError("El SVG del logo contiene código activo")
    return f"data:{m.group(1)};base64,{base64.b64encode(raw).decode()}"


# ─────────────────────────── consultas ───────────────────────────


def default_department(db: Session) -> Optional[Department]:
    return (
        db.query(Department)
        .order_by(Department.is_default.desc(), Department.sort_order, Department.created_at)
        .first()
    )


def ensure_default_department(db: Session, tenant_id: Optional[str] = None) -> Department:
    """Garantiza el departamento por defecto de la empresa (actual o indicada)."""
    tid = str(tenant_id or require_tenant_id())
    with tenant_scope(tid):
        d = default_department(db)
        if d is None:
            d = Department(slug="general", name="General", color=DEFAULT_DEPARTMENT_COLOR, label="GENERAL",
                           is_default=True, active=True, sort_order=0, settings={})
            db.add(d)
            db.flush()
            invalidate_department_cache(tid)
        elif not d.is_default:
            d.is_default = True
            db.flush()
        return d


def list_departments(db: Session, *, include_inactive: bool = True) -> list[Department]:
    q = db.query(Department)
    if not include_inactive:
        q = q.filter(Department.active.is_(True))
    return q.order_by(Department.sort_order, Department.name).all()


def get_department(db: Session, ref: str) -> Optional[Department]:
    """Por id o slug, dentro de la empresa actual."""
    ref = (ref or "").strip()
    if not ref:
        return None
    d = db.query(Department).filter(Department.slug == ref.lower()).first()
    if d is None:
        # db.get con un id que no es UUID aborta la transacción (invalid input
        # syntax) y tumba el resto de la petición: solo se intenta si lo parece.
        import uuid as _uuid

        try:
            _uuid.UUID(ref)
        except ValueError:
            return None
        try:
            d = db.get(Department, ref)
        except Exception:  # noqa: BLE001 — id no UUID
            d = None
    if d is not None and current_tenant_id() and str(d.tenant_id) != str(current_tenant_id()):
        return None
    return d


def department_out(d: Department, *, counts: dict[str, int] | None = None) -> dict[str, Any]:
    out = {
        "id": str(d.id),
        "slug": d.slug,
        "name": d.name,
        "color": d.color or DEFAULT_DEPARTMENT_COLOR,
        "label": d.label or d.name.upper()[:40],
        "description": d.description,
        "is_default": bool(d.is_default),
        "active": bool(d.active),
        "sort_order": d.sort_order or 0,
        "presupuesto_diario_cents": int((d.settings or {}).get("presupuesto_diario_cents") or 0),
    }
    if counts is not None:
        out["counts"] = counts
    return out


def department_counts(db: Session, d: Department) -> dict[str, int]:
    from app.core.tenancy import department_scope
    from app.models.agent import Agent
    from app.models.knowledge_area import KnowledgeArea
    from app.models.skill import Skill

    with department_scope(str(d.id)):
        return {
            "agentes": db.query(Agent).count(),
            "skills": db.query(Skill).count(),
            "areas_conocimiento_propias": db.query(KnowledgeArea).filter(KnowledgeArea.department_id == d.id).count(),
            "personas": db.query(TenantMembership)
            .filter(TenantMembership.tenant_id == d.tenant_id, TenantMembership.department_id == d.id)
            .count(),
        }


# ─────────────────────────── escritura ───────────────────────────


def create_department(db: Session, *, slug: str, name: str, color: str | None = None, label: str | None = None,
                      description: str | None = None, sort_order: int | None = None) -> Department:
    slug = validate_dept_slug(slug)
    if db.query(Department).filter(Department.slug == slug).first():
        raise DepartmentError("Ya existe un departamento con ese identificador")
    name = (name or "").strip()[:200]
    if not name:
        raise DepartmentError("El departamento necesita un nombre")
    n = db.query(Department).count()
    d = Department(slug=slug, name=name, color=validate_color(color), label=(label or "").strip()[:40] or None,
                   description=description, is_default=n == 0, active=True,
                   sort_order=sort_order if sort_order is not None else n, settings={})
    db.add(d)
    db.flush()
    invalidate_department_cache(str(d.tenant_id))
    return d


def update_department(db: Session, d: Department, **changes: Any) -> Department:
    if "presupuesto_diario_cents" in changes and changes["presupuesto_diario_cents"] is not None:
        budget = int(changes["presupuesto_diario_cents"])
        if budget < 0:
            raise DepartmentError("El presupuesto diario debe ser mayor o igual a cero")
        d.settings = {**(d.settings or {}), "presupuesto_diario_cents": budget}
    if "name" in changes and changes["name"] is not None:
        name = str(changes["name"]).strip()[:200]
        if not name:
            raise DepartmentError("El departamento necesita un nombre")
        d.name = name
    if "color" in changes and changes["color"] is not None:
        d.color = validate_color(changes["color"])
    if "label" in changes:
        d.label = (changes["label"] or "").strip()[:40] or None
    if "description" in changes:
        d.description = changes["description"]
    if "sort_order" in changes and changes["sort_order"] is not None:
        d.sort_order = int(changes["sort_order"])
    if "active" in changes and changes["active"] is not None:
        if not changes["active"] and d.is_default:
            raise DepartmentError("El departamento por defecto no se puede desactivar")
        d.active = bool(changes["active"])
    if changes.get("is_default"):
        for other in db.query(Department).filter(Department.id != d.id, Department.is_default.is_(True)).all():
            other.is_default = False
        d.is_default = True
        invalidate_department_cache(str(d.tenant_id))
    db.flush()
    return d


def delete_department(db: Session, d: Department) -> None:
    """Borra un departamento vacío (sin agentes). El de por defecto no se borra."""
    from app.core.tenancy import department_scope
    from app.models.agent import Agent

    if d.is_default:
        raise DepartmentError("El departamento por defecto no se puede borrar")
    with department_scope(str(d.id)):
        if db.query(Agent).count():
            raise DepartmentError("El departamento tiene agentes: muévelos o bórralos antes")
    target = default_department(db)
    db.query(TenantMembership).filter(
        TenantMembership.tenant_id == d.tenant_id, TenantMembership.department_id == d.id
    ).update({TenantMembership.department_id: target.id if target else None}, synchronize_session=False)
    db.delete(d)
    db.flush()
    invalidate_department_cache(str(d.tenant_id))


def assign_member(db: Session, m: TenantMembership, *, department_id: Optional[str] = None,
                  level: Optional[str] = None) -> TenantMembership:
    """Reasigna departamento y/o nivel de una persona (lo hace el superadmin o el admin de empresa)."""
    if department_id is not None:
        with tenant_scope(str(m.tenant_id)):
            d = get_department(db, department_id)
        if d is None:
            raise DepartmentError("Departamento no encontrado en la empresa")
        m.department_id = d.id
    if level is not None:
        if level not in LEVELS:
            raise DepartmentError(f"Nivel no válido: {level}")
        m.level = level
    db.flush()
    return m


# ─────────────────────────── contexto por petición ───────────────────────────


def resolve_request_department(db: Session, user, requested: Optional[str]) -> Optional[str]:
    """Departamento efectivo de la petición.

    - Operador de la plataforma: el que pida (cabecera X-CWP-Department o cookie); si no
      pide ninguno, el departamento por defecto de la empresa.
    - Resto: siempre el de su membresía (se ignora lo que pida).
    """
    from app.services.tenant_service import membership

    tid = current_tenant_id()
    if not tid:
        return None
    if getattr(user, "is_superadmin", False):
        if requested:
            d = get_department(db, requested)
            if d is not None:
                return str(d.id)
        d = default_department(db)
        return str(d.id) if d else None
    m = membership(db, user.id, tid)
    if m is not None and m.department_id:
        return str(m.department_id)
    d = default_department(db)
    return str(d.id) if d else None


def member_level(db: Session, user) -> str:
    """Nivel efectivo en la empresa actual (el superadmin cuenta como company_admin)."""
    from app.services.tenant_service import membership

    if getattr(user, "is_superadmin", False):
        return LEVEL_COMPANY_ADMIN
    tid = current_tenant_id()
    if not tid:
        return LEVEL_USER
    m = membership(db, user.id, tid)
    if m is None:
        return LEVEL_USER
    if m.is_owner and (m.level or LEVEL_USER) == LEVEL_USER:
        return LEVEL_COMPANY_ADMIN
    return m.level or LEVEL_USER


def is_company_admin(db: Session, user) -> bool:
    return member_level(db, user) == LEVEL_COMPANY_ADMIN


def is_department_admin(db: Session, user) -> bool:
    return member_level(db, user) in (LEVEL_COMPANY_ADMIN, LEVEL_DEPT_ADMIN)


def context_out(db: Session, user) -> dict[str, Any]:
    """Dónde estamos: empresa (logo, color), departamento (color, rótulo) y nivel."""
    tid = current_tenant_id()
    out: dict[str, Any] = {"tenant": None, "department": None, "level": member_level(db, user),
                           "is_superadmin": bool(getattr(user, "is_superadmin", False)), "can_switch": False}
    if not tid:
        return out
    with system_scope():
        t = db.get(Tenant, tid)
    if t is not None:
        out["tenant"] = {"id": str(t.id), "slug": t.slug, "name": t.name, "logo": t.logo,
                         "brand_color": t.brand_color}
    did = current_department_id()
    if did:
        d = db.get(Department, did)
        if d is not None:
            out["department"] = department_out(d)
    out["can_switch"] = out["is_superadmin"]
    return out


def run_for_each_department(fn, *, usable_only: bool = True, order=None) -> None:
    """fn(db, tenant_id, department_id) en el contexto de cada departamento activo de cada empresa."""
    from app.core.database import SessionLocal
    from app.services.tenant_service import all_tenants

    with system_scope():
        db = SessionLocal()
        try:
            pairs = [
                (str(t.id), t.slug, [(str(d.id), d.slug) for d in
                                     db.query(Department).filter(Department.tenant_id == t.id,
                                                                 Department.active.is_(True)).all()])
                for t in all_tenants(db, usable_only=usable_only)
            ]
        finally:
            db.close()
    flat = [(tid, tslug, did, dslug) for tid, tslug, depts in pairs for did, dslug in depts]
    if order is not None:
        flat = order(flat)
    for tid, tslug, did, dslug in flat:
        with tenant_scope(tid, did):
            db = SessionLocal()
            try:
                fn(db, tid, did)
            except Exception as exc:  # noqa: BLE001 — un departamento no bloquea al resto
                db.rollback()
                logger.warning("Fallo en proceso por departamento",
                               extra_data={"tenant": tslug, "department": dslug, "error": str(exc)}, exc_info=exc)
            finally:
                db.close()
