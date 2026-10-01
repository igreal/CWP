"""Consola del operador de la plataforma: empresas, planes y proveedores de IA."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_platform_operator, require_platform_operator_with_csrf
from app.core.tenancy import system_scope, tenant_scope
from app.models.tenant import TENANT_STATUSES, LlmProvider, Plan, Tenant, TenantMembership

router = APIRouter()


# ─────────────────────────── empresas ───────────────────────────


def _tenant_row(db: Session, t: Tenant, tokens: dict[str, int], members: dict[str, int]) -> dict[str, Any]:
    from app.services.tenant_service import tenant_url

    plan = db.get(Plan, t.plan_id) if t.plan_id else None
    return {
        "id": str(t.id), "slug": t.slug, "nombre": t.name, "estado": t.status,
        "plan": plan.code if plan else None, "plan_nombre": plan.name if plan else None,
        "prueba_hasta": t.trial_ends_at.isoformat() if t.trial_ends_at else None,
        "suscripcion": t.subscription_status, "cliente_stripe": t.stripe_customer_id,
        "usuarios": members.get(str(t.id), 0), "tokens_mes": tokens.get(str(t.id), 0),
        "ia_modelo": t.llm_default, "url": tenant_url(t.slug, "/app"),
        "creada": t.created_at.isoformat() if t.created_at else None,
    }


@router.get("/tenants")
def list_tenants(db: Session = Depends(get_db), user=Depends(require_platform_operator)):
    from datetime import datetime

    from app.models.llm_usage import LlmUsageEvent

    with system_scope():
        start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        tokens = dict(
            db.query(LlmUsageEvent.tenant_id, func.coalesce(func.sum(LlmUsageEvent.total_tokens), 0))
            .filter(LlmUsageEvent.created_at >= start).group_by(LlmUsageEvent.tenant_id).all()
        )
        members = dict(
            db.query(TenantMembership.tenant_id, func.count(TenantMembership.id))
            .filter(TenantMembership.is_active.is_(True)).group_by(TenantMembership.tenant_id).all()
        )
        tokens = {str(k): int(v) for k, v in tokens.items()}
        members = {str(k): int(v) for k, v in members.items()}
        return [_tenant_row(db, t, tokens, members) for t in db.query(Tenant).order_by(Tenant.created_at.desc()).all()]


class TenantCreate(BaseModel):
    slug: str = Field(min_length=3, max_length=63)
    nombre: str = Field(min_length=2, max_length=200)
    plan: Optional[str] = None
    propietario_email: Optional[str] = None
    propietario_password: Optional[str] = None
    plantilla: Optional[str] = None


@router.post("/tenants", status_code=201)
def create_tenant_endpoint(data: TenantCreate, db: Session = Depends(get_db),
                           user=Depends(require_platform_operator_with_csrf)):
    from app.core.security import get_password_hash
    from app.services.tenant_service import create_tenant

    with system_scope():
        plan = db.query(Plan).filter(Plan.code == data.plan).first() if data.plan else None
        try:
            t = create_tenant(
                db, slug=data.slug, name=data.nombre, plan=plan, status="active" if plan is None else None,
                owner_email=data.propietario_email,
                owner_password_hash=get_password_hash(data.propietario_password) if data.propietario_password else None,
            )
            db.commit()
        except ValueError as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        tid = str(t.id)
    resumen = None
    if data.plantilla:
        from app.services.org_package_loader import apply_kit_to_current_tenant

        with tenant_scope(tid):
            try:
                resumen = apply_kit_to_current_tenant(db, data.plantilla, owner_email=data.propietario_email)
            except ValueError as exc:
                db.rollback()
                raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"id": tid, "slug": data.slug, "plantilla": resumen}


class TenantPatch(BaseModel):
    nombre: Optional[str] = None
    estado: Optional[str] = None
    plan: Optional[str] = None
    prueba_hasta: Optional[str] = None
    ia_modelo: Optional[str] = None


@router.patch("/tenants/{tenant_id}")
def patch_tenant(tenant_id: str, data: TenantPatch, db: Session = Depends(get_db),
                 user=Depends(require_platform_operator_with_csrf)):
    from datetime import datetime

    from app.services.tenant_service import invalidate_tenant_cache

    with system_scope():
        t = db.get(Tenant, tenant_id)
        if t is None:
            raise HTTPException(status_code=404, detail="Empresa no encontrada")
        if data.nombre:
            t.name = data.nombre.strip()
        if data.estado:
            if data.estado not in TENANT_STATUSES:
                raise HTTPException(status_code=400, detail=f"Estado no válido: {TENANT_STATUSES}")
            t.status = data.estado
        if data.plan is not None:
            plan = db.query(Plan).filter(Plan.code == data.plan).first() if data.plan else None
            if data.plan and plan is None:
                raise HTTPException(status_code=400, detail="Plan no encontrado")
            t.plan_id = plan.id if plan else None
        if data.prueba_hasta is not None:
            t.trial_ends_at = datetime.fromisoformat(data.prueba_hasta) if data.prueba_hasta else None
        if data.ia_modelo is not None:
            t.llm_default = data.ia_modelo or None
        db.commit()
        invalidate_tenant_cache(t.slug)
        return {"ok": True}


@router.post("/tenants/{tenant_id}/plantilla/{kit}")
def apply_template(tenant_id: str, kit: str, db: Session = Depends(get_db),
                   user=Depends(require_platform_operator_with_csrf)):
    """Sustituye la organización de una empresa por una plantilla (borra la actual)."""
    from app.services.org_package_loader import apply_kit_to_current_tenant

    with tenant_scope(tenant_id):
        try:
            return apply_kit_to_current_tenant(db, kit)
        except ValueError as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/templates")
def templates(user=Depends(require_platform_operator)):
    from app.services.org_package_loader import available_kits

    return available_kits()


# ─────────────────────────── planes ───────────────────────────


class PlanIn(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    price_month_cents: int = Field(ge=0)
    currency: str = "EUR"
    trial_days: int = Field(default=14, ge=0, le=90)
    max_users: Optional[int] = Field(default=None, ge=1)
    max_agents: Optional[int] = Field(default=None, ge=1)
    monthly_tokens: Optional[int] = Field(default=None, ge=1)
    allowed_models: list[str] = []
    is_public: bool = True
    active: bool = True
    sort_order: int = 0


@router.get("/plans")
def list_plans(db: Session = Depends(get_db), user=Depends(require_platform_operator)):
    from app.services.plan_service import plan_out

    return [plan_out(p) for p in db.query(Plan).order_by(Plan.sort_order).all()]


@router.post("/plans", status_code=201)
def upsert_plan(data: PlanIn, db: Session = Depends(get_db), user=Depends(require_platform_operator_with_csrf)):
    from app.services.plan_service import plan_out

    p = db.query(Plan).filter(Plan.code == data.code).first()
    if p is None:
        p = Plan(code=data.code, features={})
        db.add(p)
    price_changed = p.price_month_cents != data.price_month_cents or (p.currency or "EUR") != data.currency
    for k, v in data.model_dump().items():
        setattr(p, k, v)
    if price_changed:
        p.stripe_price_id = None  # se crea un precio nuevo en Stripe al siguiente checkout
    db.commit()
    return plan_out(p)


@router.post("/plans/{code}/stripe")
def sync_plan_stripe(code: str, db: Session = Depends(get_db), user=Depends(require_platform_operator_with_csrf)):
    from app.services.billing_service import BillingError, ensure_stripe_price

    p = db.query(Plan).filter(Plan.code == code).first()
    if p is None:
        raise HTTPException(status_code=404, detail="Plan no encontrado")
    try:
        return {"stripe_price_id": ensure_stripe_price(db, p)}
    except BillingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ─────────────────────────── proveedores de IA ───────────────────────────


def provider_out(p: LlmProvider) -> dict[str, Any]:
    from app.core.crypto import mask_secret
    from app.services.llm.llm_router import provider_api_key

    return {
        "id": str(p.id), "slug": p.slug, "name": p.name, "kind": p.kind, "preset": p.preset,
        "base_url": p.base_url, "api_version": p.api_version, "models": p.models or [],
        "enabled": p.enabled, "is_default": p.is_default, "api_key": mask_secret(provider_api_key(p)),
        "headers": (p.extra or {}).get("headers") or {},
    }


@router.get("/llm/presets")
def llm_presets(user=Depends(require_platform_operator)):
    from app.services.llm.llm_router import PRESETS

    return [{"preset": k, **v} for k, v in PRESETS.items()]


@router.get("/llm/providers")
def list_llm_providers(db: Session = Depends(get_db), user=Depends(require_platform_operator)):
    from app.services.llm.llm_router import list_providers

    return [provider_out(p) for p in list_providers(db, enabled_only=False)]


class ProviderIn(BaseModel):
    slug: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9][a-z0-9-]*$")
    name: str = Field(min_length=2, max_length=120)
    kind: str = Field(default="openai", pattern=r"^(openai|azure)$")
    preset: Optional[str] = None
    base_url: Optional[str] = Field(default=None, max_length=400)
    api_version: Optional[str] = None
    api_key: Optional[str] = Field(default=None, max_length=500, description="Vacío = no cambiar; '-' = borrar")
    models: list[dict[str, Any]] = []
    enabled: bool = True
    is_default: bool = False
    headers: dict[str, str] = {}


@router.post("/llm/providers", status_code=201)
def upsert_llm_provider(data: ProviderIn, db: Session = Depends(get_db),
                        user=Depends(require_platform_operator_with_csrf)):
    from app.services.llm.llm_router import reset_clients, set_provider_api_key, sync_provider_prices

    p = db.query(LlmProvider).filter(LlmProvider.slug == data.slug).first()
    if p is None:
        p = LlmProvider(slug=data.slug, extra={})
        db.add(p)
    for m in data.models:
        if not str(m.get("id") or "").strip():
            raise HTTPException(status_code=400, detail="Cada modelo necesita un id")
    p.name, p.kind, p.preset = data.name, data.kind, data.preset
    p.base_url = (data.base_url or "").strip() or None
    p.api_version = data.api_version
    p.models = data.models
    p.enabled = data.enabled
    p.extra = {**(p.extra or {}), "headers": data.headers}
    if data.api_key == "-":
        set_provider_api_key(p, None)
    elif data.api_key:
        set_provider_api_key(p, data.api_key.strip())
    if data.is_default:
        db.query(LlmProvider).filter(LlmProvider.slug != data.slug).update({"is_default": False})
    p.is_default = data.is_default
    db.commit()
    reset_clients()
    sync_provider_prices(db, p)
    return provider_out(p)


@router.delete("/llm/providers/{slug}", status_code=204)
def delete_llm_provider(slug: str, db: Session = Depends(get_db), user=Depends(require_platform_operator_with_csrf)):
    p = db.query(LlmProvider).filter(LlmProvider.slug == slug).first()
    if p is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")
    db.delete(p)
    db.commit()


@router.post("/llm/providers/{slug}/probar")
def ping_llm_provider(slug: str, model: Optional[str] = None, db: Session = Depends(get_db),
                      user=Depends(require_platform_operator_with_csrf)):
    from app.services.llm.llm_router import ping_provider

    p = db.query(LlmProvider).filter(LlmProvider.slug == slug).first()
    if p is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")
    return ping_provider(p, model)


@router.get("/llm/providers/{slug}/modelos-remotos")
def remote_models(slug: str, db: Session = Depends(get_db), user=Depends(require_platform_operator)):
    from app.services.llm.llm_router import discover_models

    p = db.query(LlmProvider).filter(LlmProvider.slug == slug).first()
    if p is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")
    return {"models": discover_models(p)}


@router.get("/resumen")
def summary(db: Session = Depends(get_db), user=Depends(require_platform_operator)):
    with system_scope():
        rows = dict(db.query(Tenant.status, func.count(Tenant.id)).group_by(Tenant.status).all())
        mrr = 0
        for t in db.query(Tenant).filter(Tenant.status == "active").all():
            plan = db.get(Plan, t.plan_id) if t.plan_id else None
            mrr += plan.price_month_cents if plan else 0
        return {"empresas_por_estado": rows, "mrr_cents": mrr, "empresas": sum(rows.values())}
