"""API pública de la plataforma (sin empresa): planes, alta de empresas, webhooks de Stripe
y verificación de dominios para el TLS bajo demanda del proxy."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, EmailStr, Field
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.logger import get_logger
from app.core.tenancy import system_scope, tenant_scope
from app.models.tenant import Plan, Tenant

logger = get_logger(__name__)
router = APIRouter()


class SignupIn(BaseModel):
    empresa: str = Field(min_length=2, max_length=200)
    slug: str = Field(min_length=3, max_length=63)
    nombre: str = Field(min_length=1, max_length=120)
    apellidos: Optional[str] = Field(default=None, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    plan: str = Field(min_length=2, max_length=40)
    plantilla: Optional[str] = Field(default=None, max_length=60)
    acepta_condiciones: bool = False


@router.get("/info")
def platform_info():
    from app.services.billing_service import stripe_enabled

    return {
        "base_domain": settings.CWP_BASE_DOMAIN or None,
        "signup_enabled": settings.PUBLIC_SIGNUP_ENABLED,
        "stripe": stripe_enabled(),
        "stripe_publishable_key": settings.STRIPE_PUBLISHABLE_KEY or None,
    }


@router.get("/plans")
def list_public_plans(db: Session = Depends(get_db)):
    from app.services.plan_service import plan_out, public_plans

    with system_scope():
        return [plan_out(p) for p in public_plans(db)]


@router.get("/templates")
def list_templates():
    from app.services.org_package_loader import available_kits

    return [{"code": "", "name": "Empresa vacía"}] + available_kits()


@router.get("/slug-available")
def slug_available(slug: str = Query(..., max_length=63), db: Session = Depends(get_db)):
    from app.services.tenant_service import validate_slug

    try:
        s = validate_slug(slug)
    except ValueError as exc:
        return {"available": False, "reason": str(exc)}
    with system_scope():
        taken = db.query(Tenant).filter(Tenant.slug == s).first() is not None
    return {"available": not taken, "slug": s, "reason": "Ya está en uso" if taken else None}


@router.post("/signup", status_code=201)
async def signup(data: SignupIn, request: Request, db: Session = Depends(get_db)):
    """Alta de una empresa: empresa en prueba + propietario + (opcional) plantilla + checkout."""
    from app.core.password_validator import validate_password_strength
    from app.core.security import get_password_hash, verify_password
    from app.models.user import User
    from app.services.billing_service import BillingError, create_checkout, stripe_enabled
    from app.services.tenant_service import create_tenant, tenant_url
    from app.utils.rate_limit_helpers import apply_rate_limit

    if not settings.PUBLIC_SIGNUP_ENABLED:
        raise HTTPException(status_code=403, detail="El alta pública no está abierta")
    if not data.acepta_condiciones:
        raise HTTPException(status_code=400, detail="Debes aceptar las condiciones del servicio")
    ip = get_remote_address(request)
    await apply_rate_limit(request, "5/hour", lambda: f"signup:{ip}", "Demasiadas altas desde esta dirección.")
    ok, errors = validate_password_strength(data.password)
    if not ok:
        raise HTTPException(status_code=400, detail="; ".join(errors))

    email = data.email.lower().strip()
    with system_scope():
        plan = db.query(Plan).filter(Plan.code == data.plan, Plan.active.is_(True), Plan.is_public.is_(True)).first()
        if plan is None:
            raise HTTPException(status_code=400, detail="Plan no disponible")
        existing = db.query(User).filter(User.email == email).first()
        if existing is not None and not verify_password(data.password, existing.hashed_password):
            raise HTTPException(status_code=409,
                                detail="Ese email ya tiene cuenta: usa su contraseña para crear otra empresa")
        try:
            tenant = create_tenant(
                db, slug=data.slug, name=data.empresa, plan=plan,
                owner_email=email, owner_password_hash=None if existing else get_password_hash(data.password),
                owner_first_name=data.nombre.strip(), owner_last_name=(data.apellidos or "").strip() or None,
            )
            db.commit()
        except ValueError as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        tid, slug = str(tenant.id), tenant.slug

    resumen_plantilla = None
    if data.plantilla:
        from app.services.org_package_loader import apply_kit_to_current_tenant

        with tenant_scope(tid):
            try:
                resumen_plantilla = apply_kit_to_current_tenant(db, data.plantilla, owner_email=email)
            except Exception as exc:  # noqa: BLE001 — la empresa queda creada aunque falle la plantilla
                db.rollback()
                logger.warning("Plantilla no aplicada en el alta", extra_data={"tenant": slug, "error": str(exc)})
                resumen_plantilla = {"error": str(exc)}

    checkout_url = None
    if plan.price_month_cents > 0 and stripe_enabled():
        with system_scope():
            t = db.get(Tenant, tid)
            try:
                checkout_url = create_checkout(db, t, plan)
            except BillingError as exc:
                logger.warning("Checkout no disponible en el alta", extra_data={"error": str(exc)})
            except Exception as exc:  # noqa: BLE001
                logger.warning("Fallo creando el checkout", extra_data={"error": str(exc)}, exc_info=exc)
    logger.info("Alta de empresa", extra_data={"slug": slug, "plan": plan.code})
    return {
        "slug": slug,
        "url": tenant_url(slug, "/login"),
        "checkout_url": checkout_url,
        "prueba_dias": plan.trial_days,
        "plantilla": resumen_plantilla,
    }


@router.post("/billing/webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    from app.services.billing_service import BillingError, construct_event, handle_event

    payload = await request.body()
    try:
        event = construct_event(payload, request.headers.get("stripe-signature"))
    except BillingError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — firma inválida
        raise HTTPException(status_code=400, detail="Firma de Stripe inválida") from exc
    with system_scope():
        result = handle_event(db, dict(event))
    return {"ok": True, "resultado": result}


@router.get("/tls-ask")
def tls_ask(domain: str = Query(..., max_length=255), db: Session = Depends(get_db)):
    """Caddy on_demand_tls: solo emite certificado para subdominios de empresas existentes."""
    from app.services.tenant_service import slug_from_host

    slug, platform = slug_from_host(domain)
    if platform and slug is None:
        return {"ok": True}
    if not slug:
        raise HTTPException(status_code=404, detail="Dominio desconocido")
    with system_scope():
        exists = db.query(Tenant).filter(Tenant.slug == slug).first() is not None
    if not exists:
        raise HTTPException(status_code=404, detail="Empresa desconocida")
    return {"ok": True}


@router.get("/google/callback")
def google_callback(
    code: str = Query("", max_length=2048),
    state: str = Query("", max_length=4096),
    error: str = Query("", max_length=200),
    request: Request = None,
    db: Session = Depends(get_db),
):
    """Vuelta del consentimiento de Google (URI de redirección única de la plataforma)."""
    from urllib.parse import quote

    from fastapi.responses import RedirectResponse

    from app.services import integration_service as IS
    from app.services.tenant_service import membership, platform_url, tenant_url

    try:
        data = IS.verify_state(state)
    except IS.IntegrationError as exc:
        return RedirectResponse(platform_url(f"/?google=error&msg={quote(str(exc))}"), status_code=302)
    # El callback debe venir del navegador que inició el flujo (nonce HttpOnly en cookie)
    cookie_nonce = request.cookies.get("cwp_google_nonce") if request else None
    if data.get("bn") and cookie_nonce != data["bn"]:
        return RedirectResponse(platform_url("/?google=error&msg=navegador-no-vinculado"), status_code=302)
    tid, uid = data["tid"], data["uid"]
    with system_scope():
        tenant = db.get(Tenant, tid)
        allowed = tenant is not None and membership(db, uid, tid) is not None
        slug = tenant.slug if tenant else None
    if not allowed:
        return RedirectResponse(platform_url("/?google=error"), status_code=302)
    prov = str(data.get("prov") or "google")
    if prov not in ("google", "youtube"):
        prov = "google"
    dpt = str(data.get("dpt") or "")
    provider = f"{prov}:{dpt}" if dpt else prov
    dest = "/app/empresa?seccion=integraciones&google="
    if error or not code:
        return RedirectResponse(tenant_url(slug, dest + "cancelado"), status_code=302)
    with tenant_scope(tid):
        try:
            IS.exchange_code(db, code, provider)
        except IS.IntegrationError as exc:
            db.rollback()
            logger.warning("Fallo conectando Google", extra_data={"tenant": slug, "error": str(exc)})
            return RedirectResponse(tenant_url(slug, dest + "error&msg=" + quote(str(exc))), status_code=302)
    return RedirectResponse(tenant_url(slug, dest + "ok"), status_code=302)
