"""CWP 5.0 · contexto (dónde estoy), departamentos, identidad visual y cambio de contexto.

- GET  /api/contexto                       empresa (logo, color), departamento (color, rótulo), nivel
- POST /api/contexto/cambiar               solo superadmin: empresa y/o departamento (cookies)
- GET  /api/departamentos                  departamentos de la empresa
- POST /api/departamentos                  alta (superadmin o admin de empresa)
- PATCH/DELETE /api/departamentos/{ref}    edición (color/rótulo también el admin de ese depto)
- PUT  /api/departamentos/marca            logo y color de la empresa (superadmin o admin de empresa)
- GET  /api/departamentos/miembros         personas con su departamento y nivel
- PATCH /api/departamentos/miembros/{uid}  reasignar departamento / nivel
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_current_user, verify_csrf
from app.core.tenancy import current_department_id, current_tenant_id, system_scope, tenant_scope
from app.models.department import Department
from app.models.tenant import Tenant, TenantMembership
from app.models.user import User
from app.services import department_service as ds

router = APIRouter()

COOKIE_MAX_AGE = 60 * 60 * 24 * 30


def _require_tenant() -> str:
    tid = current_tenant_id()
    if not tid:
        raise HTTPException(status_code=400, detail="Elige una empresa")
    return tid


def _require_company_admin(db: Session, user: User) -> None:
    if not ds.is_company_admin(db, user):
        raise HTTPException(status_code=403, detail="Solo el administrador de la empresa o el superadmin")


def _bad(exc: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


# ─────────────────────────── contexto ───────────────────────────


@router.get("/contexto")
def get_context(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    out = ds.context_out(db, user)
    if out["is_superadmin"]:
        with system_scope():
            out["tenants"] = [
                {"id": str(t.id), "slug": t.slug, "name": t.name, "logo": t.logo, "brand_color": t.brand_color,
                 "status": t.status}
                for t in db.query(Tenant).order_by(Tenant.name).all()
            ]
    if current_tenant_id() and (out["is_superadmin"] or out["level"] == ds.LEVEL_COMPANY_ADMIN):
        out["departments"] = [ds.department_out(d) for d in ds.list_departments(db, include_inactive=False)]
    elif out.get("department"):
        out["departments"] = [out["department"]]
    else:
        out["departments"] = []
    return out


class SwitchIn(BaseModel):
    tenant: Optional[str] = Field(default=None, description="slug de la empresa")
    department: Optional[str] = Field(default=None, description="slug o id del departamento")


@router.post("/contexto/cambiar")
def switch_context(data: SwitchIn, response: Response, db: Session = Depends(get_db),
                   user: User = Depends(verify_csrf)):
    """Solo el superadmin cambia de empresa y de departamento."""
    if not getattr(user, "is_superadmin", False):
        raise HTTPException(status_code=403, detail="Solo el superadmin puede cambiar de empresa o departamento")
    secure = settings.ENVIRONMENT == "production" or settings.APP_SECURITY_MODE == "production"
    tenant_id = current_tenant_id()
    tenant_slug = None
    if data.tenant:
        with system_scope():
            t = db.query(Tenant).filter(Tenant.slug == data.tenant.strip().lower()).first()
        if t is None:
            raise HTTPException(status_code=404, detail="Empresa no encontrada")
        tenant_id, tenant_slug = str(t.id), t.slug
        response.set_cookie("cwp_tenant", t.slug, max_age=COOKIE_MAX_AGE, httponly=True, samesite="lax",
                            secure=secure, path="/")
    dept_out = None
    if tenant_id:
        with tenant_scope(tenant_id):
            d = ds.get_department(db, data.department) if data.department else ds.default_department(db)
            if data.department and d is None:
                raise HTTPException(status_code=404, detail="Departamento no encontrado en esa empresa")
            if d is not None:
                dept_out = ds.department_out(d)
                response.set_cookie("cwp_dept", d.slug, max_age=COOKIE_MAX_AGE, httponly=True, samesite="lax",
                                    secure=secure, path="/")
    elif data.department:
        raise HTTPException(status_code=400, detail="Elige primero una empresa")
    return {"ok": True, "tenant": tenant_slug, "department": dept_out}


# ─────────────────────────── departamentos ───────────────────────────


@router.get("/departamentos")
def list_departments(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_tenant()
    if ds.is_company_admin(db, user):
        rows = ds.list_departments(db)
    else:
        did = current_department_id()
        rows = [d for d in ds.list_departments(db) if str(d.id) == str(did)]
    return [ds.department_out(d, counts=ds.department_counts(db, d)) for d in rows]


class DepartmentIn(BaseModel):
    slug: str = Field(min_length=1, max_length=63)
    name: str = Field(min_length=1, max_length=200)
    color: Optional[str] = None
    label: Optional[str] = Field(default=None, max_length=40)
    description: Optional[str] = None
    sort_order: Optional[int] = None


@router.post("/departamentos", status_code=201)
def create_department(data: DepartmentIn, db: Session = Depends(get_db), user: User = Depends(verify_csrf)):
    _require_tenant()
    _require_company_admin(db, user)
    try:
        d = ds.create_department(db, **data.model_dump())
    except ds.DepartmentError as exc:
        raise _bad(exc) from exc
    db.commit()
    return ds.department_out(d)


class DepartmentPatch(BaseModel):
    name: Optional[str] = Field(default=None, max_length=200)
    color: Optional[str] = None
    label: Optional[str] = Field(default=None, max_length=40)
    description: Optional[str] = None
    sort_order: Optional[int] = None
    active: Optional[bool] = None
    is_default: Optional[bool] = None
    presupuesto_diario_cents: Optional[int] = Field(default=None, ge=0)


def _dept_or_404(db: Session, ref: str) -> Department:
    d = ds.get_department(db, ref)
    if d is None:
        raise HTTPException(status_code=404, detail="Departamento no encontrado")
    return d


@router.patch("/departamentos/{ref}")
def update_department(ref: str, data: DepartmentPatch, db: Session = Depends(get_db),
                      user: User = Depends(verify_csrf)):
    _require_tenant()
    d = _dept_or_404(db, ref)
    changes = data.model_dump(exclude_unset=True)
    if not ds.is_company_admin(db, user):
        # El admin de departamento solo cambia la identidad visual de su propio departamento
        own = str(d.id) == str(current_department_id())
        if not (own and ds.is_department_admin(db, user)) or set(changes) - {"color", "label"}:
            raise HTTPException(status_code=403, detail="Sin permiso para editar este departamento")
    try:
        ds.update_department(db, d, **changes)
    except ds.DepartmentError as exc:
        raise _bad(exc) from exc
    db.commit()
    return ds.department_out(d)


@router.delete("/departamentos/{ref}", status_code=204)
def delete_department(ref: str, db: Session = Depends(get_db), user: User = Depends(verify_csrf)):
    _require_tenant()
    _require_company_admin(db, user)
    d = _dept_or_404(db, ref)
    try:
        ds.delete_department(db, d)
    except ds.DepartmentError as exc:
        raise _bad(exc) from exc
    db.commit()
    return Response(status_code=204)


# ─────────────────────────── marca de la empresa ───────────────────────────


class BrandingIn(BaseModel):
    logo: Optional[str] = Field(default=None, description="data URL (png, svg, jpeg, webp ≤512 KB); '' borra")
    brand_color: Optional[str] = None


@router.put("/departamentos/marca")
def update_branding(data: BrandingIn, db: Session = Depends(get_db), user: User = Depends(verify_csrf)):
    tid = _require_tenant()
    _require_company_admin(db, user)
    t = db.get(Tenant, tid)
    if t is None:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")
    try:
        if data.logo is not None:
            t.logo = ds.validate_logo(data.logo)
        if data.brand_color is not None:
            t.brand_color = ds.validate_color(data.brand_color) if data.brand_color else None
    except ds.DepartmentError as exc:
        raise _bad(exc) from exc
    db.commit()
    return {"logo": t.logo, "brand_color": t.brand_color}


# ─────────────────────────── miembros ───────────────────────────


@router.get("/departamentos/miembros")
def list_members(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    tid = _require_tenant()
    _require_company_admin(db, user)
    depts = {str(d.id): d for d in ds.list_departments(db)}
    rows = (
        db.query(TenantMembership, User)
        .join(User, User.id == TenantMembership.user_id)
        .filter(TenantMembership.tenant_id == tid)
        .order_by(User.email)
        .all()
    )
    return [
        {
            "user_id": str(u.id), "email": u.email,
            "name": " ".join(x for x in [u.first_name, u.last_name] if x) or u.email,
            "level": m.level or ds.LEVEL_USER, "is_owner": bool(m.is_owner), "active": bool(m.is_active),
            "department": ds.department_out(depts[str(m.department_id)]) if str(m.department_id) in depts else None,
        }
        for m, u in rows
    ]


class MemberPatch(BaseModel):
    department: Optional[str] = None
    level: Optional[str] = None


@router.patch("/departamentos/miembros/{user_id}")
def update_member(user_id: str, data: MemberPatch, db: Session = Depends(get_db), user: User = Depends(verify_csrf)):
    tid = _require_tenant()
    _require_company_admin(db, user)
    m = (
        db.query(TenantMembership)
        .filter(TenantMembership.tenant_id == tid, TenantMembership.user_id == user_id)
        .first()
    )
    if m is None:
        raise HTTPException(status_code=404, detail="Esa persona no pertenece a la empresa")
    if data.level == ds.LEVEL_COMPANY_ADMIN and not getattr(user, "is_superadmin", False) \
            and not ds.is_company_admin(db, user):
        raise HTTPException(status_code=403, detail="Sin permiso para nombrar administradores de empresa")
    try:
        ds.assign_member(db, m, department_id=data.department, level=data.level)
    except ds.DepartmentError as exc:
        raise _bad(exc) from exc
    db.commit()
    return {"ok": True, "user_id": user_id, "department_id": str(m.department_id) if m.department_id else None,
            "level": m.level}
