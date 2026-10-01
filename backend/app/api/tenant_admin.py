"""Ajustes de la empresa: datos, modelo de IA, uso y suscripción."""
from __future__ import annotations

from typing import Optional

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
