"""Ajustes de la empresa: datos, modelo de IA, uso y suscripción."""
from __future__ import annotations

from typing import Optional

import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_page_edit, require_page_view
from app.core.tenancy import current_tenant_id, system_scope
from app.models.tenant import Plan, Tenant

router = APIRouter()


def _tenant(db: Session) -> Tenant:
    tid = current_tenant_id()
    if not tid:
        raise HTTPException(status_code=400, detail="Sin empresa")
    t = db.get(Tenant, tid)
    if t is None:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")
    return t


def tenant_out(db: Session, t: Tenant) -> dict:
    from app.services.billing_service import stripe_enabled
    from app.services.plan_service import plan_out, usage_summary
    from app.services.tenant_service import tenant_url

    plan = db.get(Plan, t.plan_id) if t.plan_id else None
    return {
        "id": str(t.id), "slug": t.slug, "nombre": t.name, "estado": t.status,
        "url": tenant_url(t.slug, "/app"),
        "prueba_hasta": t.trial_ends_at.isoformat() if t.trial_ends_at else None,
        "plan": plan_out(plan) if plan else None,
        "suscripcion": {"estado": t.subscription_status,
                        "fin_periodo": t.current_period_end.isoformat() if t.current_period_end else None,
                        "cliente": bool(t.stripe_customer_id)},
        "cobros_disponibles": stripe_enabled(),
        "ia_modelo": t.llm_default,
        "uso": usage_summary(db),
    }


@router.get("/info")
def get_info(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return tenant_out(db, _tenant(db))


class TenantUpdate(BaseModel):
    nombre: Optional[str] = Field(default=None, min_length=2, max_length=200)


@router.patch("/info")
def update_info(data: TenantUpdate, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    t = _tenant(db)
    if data.nombre:
        t.name = data.nombre.strip()
        t.settings = {**(t.settings or {}), "org_name": t.name}
        from app.services.tenant_service import invalidate_tenant_cache

        invalidate_tenant_cache(t.slug)
    db.commit()
    return tenant_out(db, t)


# ─────────────────────────── IA ───────────────────────────


@router.get("/llm")
def get_llm(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    from app.services.llm.llm_router import models_for_tenant, tenant_default_ref

    t = _tenant(db)
    return {"modelos": models_for_tenant(db), "por_defecto": t.llm_default, "efectivo": tenant_default_ref(db)}


class LlmChoice(BaseModel):
    por_defecto: Optional[str] = Field(default=None, max_length=160)


@router.put("/llm")
def set_llm(data: LlmChoice, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.services.llm.llm_router import models_for_tenant

    t = _tenant(db)
    ref = (data.por_defecto or "").strip() or None
    if ref and ref not in {m["ref"] for m in models_for_tenant(db)}:
        raise HTTPException(status_code=400, detail="Ese modelo no está disponible en tu plan")
    t.llm_default = ref
    db.commit()
    return get_llm(db, user)


@router.post("/llm/probar")
def test_llm(data: LlmChoice, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.services.llm.llm_router import LlmModelNotAllowed, ping_provider, resolve

    try:
        r = resolve(db, data.por_defecto)
    except LlmModelNotAllowed as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if r.provider is None:
        from app.services.llm.foundry_client import ping_llm

        return ping_llm()
    return {**ping_provider(r.provider, r.model), "ref": r.ref}


# ─────────────────────────── suscripción ───────────────────────────


class CheckoutIn(BaseModel):
    plan: str = Field(min_length=2, max_length=40)


@router.get("/billing/plans")
def billing_plans(db: Session = Depends(get_db), user=Depends(get_current_user)):
    from app.services.plan_service import plan_out, public_plans

    return [plan_out(p) for p in public_plans(db)]


@router.post("/billing/checkout")
def billing_checkout(data: CheckoutIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.services.billing_service import BillingError, change_or_checkout

    t = _tenant(db)
    plan = db.query(Plan).filter(Plan.code == data.plan, Plan.active.is_(True)).first()
    if plan is None:
        raise HTTPException(status_code=400, detail="Plan no disponible")
    with system_scope():
        try:
            return {"url": change_or_checkout(db, t, plan)}
        except BillingError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/billing/portal")
def billing_portal(db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.services.billing_service import BillingError, create_portal

    t = _tenant(db)
    try:
        return {"url": create_portal(db, t)}
    except BillingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/mis-empresas")
def my_tenants(db: Session = Depends(get_db), user=Depends(get_current_user)):
    from app.services.tenant_service import tenant_url, user_tenants

    return [{"slug": t.slug, "nombre": t.name, "url": tenant_url(t.slug, "/app"),
             "actual": str(t.id) == str(current_tenant_id())} for t in user_tenants(db, user.id)]


# ─────────────────────────── suscripciones de IA ───────────────────────────


def _sub_out(s) -> dict:
    return {
        "id": str(s.id), "proveedor": s.provider, "nombre": s.name,
        "tiene_clave": bool(s.api_key_enc), "base_url": s.base_url,
        "modelos": list(s.models or []), "prioridad": s.priority,
        "activa": s.is_active, "tope_mensual_cents": s.monthly_budget_cents,
    }


@router.get("/ia/suscripciones")
def list_llm_subs(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    """Suscripciones de IA contratadas por la empresa (sin las claves)."""
    from app.models.tenant import TenantLlmSubscription

    _tenant(db)
    subs = (db.query(TenantLlmSubscription)
            .order_by(TenantLlmSubscription.priority.desc(), TenantLlmSubscription.created_at)
            .all())
    return [_sub_out(s) for s in subs]


class LlmSubIn(BaseModel):
    proveedor: str = Field(min_length=2, max_length=40)
    nombre: str = Field(min_length=2, max_length=120)
    api_key: Optional[str] = Field(default=None, max_length=400)
    base_url: Optional[str] = Field(default=None, max_length=300)
    modelos: list[str] = Field(default_factory=list, max_length=40)
    prioridad: int = 0
    activa: bool = True
    tope_mensual_cents: Optional[int] = None


@router.post("/ia/suscripciones")
def create_llm_sub(data: LlmSubIn, db: Session = Depends(get_db),
                   user=Depends(require_page_edit("config"))):
    from app.core.crypto import encrypt_str
    from app.models.tenant import TenantLlmSubscription

    _tenant(db)
    prov = data.proveedor.strip().lower()
    if db.query(TenantLlmSubscription).filter(TenantLlmSubscription.provider == prov).first():
        raise HTTPException(status_code=400, detail=f"Ya hay una suscripción de {prov}")
    s = TenantLlmSubscription(
        provider=prov, name=data.nombre.strip(),
        api_key_enc=encrypt_str(data.api_key) if data.api_key else None,
        base_url=(data.base_url or "").strip() or None,
        models=[m.strip() for m in data.modelos if m.strip()],
        priority=data.prioridad, is_active=bool(data.activa),
        monthly_budget_cents=data.tope_mensual_cents,
    )
    db.add(s)
    db.commit()
    return _sub_out(s)


@router.put("/ia/suscripciones/{sub_id}")
def update_llm_sub(sub_id: str, data: LlmSubIn, db: Session = Depends(get_db),
                   user=Depends(require_page_edit("config"))):
    from app.core.crypto import encrypt_str
    from app.models.tenant import TenantLlmSubscription

    _tenant(db)
    s = db.get(TenantLlmSubscription, sub_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Suscripción no encontrada")
    s.name = data.nombre.strip()
    if data.api_key:
        s.api_key_enc = encrypt_str(data.api_key)
    s.base_url = (data.base_url or "").strip() or None
    s.models = [m.strip() for m in data.modelos if m.strip()]
    s.priority = data.prioridad
    s.is_active = bool(data.activa)
    s.monthly_budget_cents = data.tope_mensual_cents
    db.commit()
    return _sub_out(s)


@router.delete("/ia/suscripciones/{sub_id}")
def delete_llm_sub(sub_id: str, db: Session = Depends(get_db),
                   user=Depends(require_page_edit("config"))):
    from app.models.tenant import TenantLlmSubscription

    _tenant(db)
    s = db.get(TenantLlmSubscription, sub_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Suscripción no encontrada")
    db.delete(s)
    db.commit()
    return {"ok": True}


@router.post("/ia/suscripciones/{sub_id}/probar")
def test_llm_sub(sub_id: str, db: Session = Depends(get_db),
                 user=Depends(require_page_edit("config"))):
    """Ping al proveedor de la suscripción (modelo eficiente por defecto)."""
    from app.services.llm.task_router import ping_tenant_subscription

    _tenant(db)
    out = ping_tenant_subscription(db, sub_id)
    if out is None:
        raise HTTPException(status_code=404, detail="Suscripción no encontrada")
    return out


# ─────────────────────────── marca (logo + color) ───────────────────────────


class BrandingIn(BaseModel):
    logo: Optional[str] = Field(default=None)            # data URL (≤ 400 KB)
    color: Optional[str] = Field(default=None, max_length=9)  # «#rrggbb»


@router.put("/branding")
def set_branding(data: BrandingIn, db: Session = Depends(get_db),
                 user=Depends(require_page_edit("config"))):
    t = _tenant(db)
    if data.logo is not None:
        logo = data.logo.strip()
        if logo and not logo.startswith("data:image/"):
            raise HTTPException(status_code=400, detail="El logo debe ser una imagen (data URL)")
        if len(logo) > 400_000:
            raise HTTPException(status_code=400, detail="Logo demasiado grande (máx. ~300 KB)")
        t.logo = logo or None
    if data.color is not None:
        c = data.color.strip()
        if c and not re.fullmatch(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", c):
            raise HTTPException(status_code=400, detail="Color inválido (usa #rrggbb)")
        t.brand_color = c or None
    db.commit()
    return {"logo": bool(t.logo), "color": t.brand_color}


@router.get("/branding")
def get_branding(db: Session = Depends(get_db), user=Depends(get_current_user)):
    t = _tenant(db)
    return {"logo": t.logo, "color": t.brand_color}
