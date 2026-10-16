"""Cobros con Stripe: checkout de suscripción, portal del cliente, webhooks y pruebas vencidas.

Flujo:
1. Alta pública → empresa en prueba (trial) sin tarjeta, o directamente a pago.
2. «Suscribirse» → Stripe Checkout (modo suscripción) con el precio del plan.
3. Webhooks → estado de la empresa (active / trial / past_due / cancelled) y plan.
4. «Gestionar suscripción» → portal de cliente de Stripe (tarjeta, facturas, baja).
5. Prueba vencida sin suscripción → empresa suspendida (el ticker lo revisa cada hora).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.models.tenant import (
    TENANT_ACTIVE,
    TENANT_CANCELLED,
    TENANT_PAST_DUE,
    TENANT_PENDING,
    TENANT_SUSPENDED,
    TENANT_TRIAL,
    BillingEvent,
    Plan,
    Tenant,
)
from app.services.tenant_service import invalidate_tenant_cache, tenant_url

logger = get_logger(__name__)


class BillingError(RuntimeError):
    pass


def stripe_enabled() -> bool:
    return bool((settings.STRIPE_SECRET_KEY or "").strip())


def _stripe():
    if not stripe_enabled():
        raise BillingError("Los cobros no están configurados en la plataforma (falta STRIPE_SECRET_KEY).")
    import stripe

    stripe.api_key = settings.STRIPE_SECRET_KEY.strip()
    return stripe


# ─────────────────────────── precios de planes ───────────────────────────


def ensure_stripe_price(db: Session, plan: Plan) -> str:
    """Crea producto y precio mensual en Stripe para el plan (si no tiene)."""
    if plan.stripe_price_id:
        return plan.stripe_price_id
    if plan.price_month_cents <= 0:
        raise BillingError("Un plan gratuito no necesita precio en Stripe.")
    stripe = _stripe()
    product = stripe.Product.create(name=f"Kiril · {plan.name}", metadata={"plan_code": plan.code})
    price = stripe.Price.create(
        product=product["id"], unit_amount=int(plan.price_month_cents), currency=plan.currency.lower(),
        recurring={"interval": "month"}, metadata={"plan_code": plan.code},
    )
    plan.stripe_price_id = price["id"]
    db.commit()
    return plan.stripe_price_id


# ─────────────────────────── checkout y portal ───────────────────────────


def _owner_email(db: Session, tenant: Tenant) -> Optional[str]:
    from app.models.user import User

    if tenant.owner_user_id:
        u = db.get(User, tenant.owner_user_id)
        return u.email if u else None
    return None


def create_checkout(db: Session, tenant: Tenant, plan: Plan) -> str:
    stripe = _stripe()
    price_id = ensure_stripe_price(db, plan)
    if not tenant.stripe_customer_id:
        customer = stripe.Customer.create(
            email=_owner_email(db, tenant), name=tenant.name,
            metadata={"tenant_id": str(tenant.id), "tenant_slug": tenant.slug},
        )
        tenant.stripe_customer_id = customer["id"]
        db.commit()
    params: dict[str, Any] = {
        "mode": "subscription",
        "customer": tenant.stripe_customer_id,
        "line_items": [{"price": price_id, "quantity": 1}],
        "client_reference_id": str(tenant.id),
        "metadata": {"tenant_id": str(tenant.id), "plan_code": plan.code},
        "subscription_data": {"metadata": {"tenant_id": str(tenant.id), "plan_code": plan.code}},
        "success_url": tenant_url(tenant.slug, "/app/empresa?seccion=suscripcion&pago=ok"),
        "cancel_url": tenant_url(tenant.slug, "/app/empresa?seccion=suscripcion"),
        "allow_promotion_codes": True,
        "billing_address_collection": "required",
        "tax_id_collection": {"enabled": True},
        "locale": "es",
    }
    # Días de prueba que le queden a la empresa
    if tenant.status == TENANT_TRIAL and tenant.trial_ends_at and tenant.trial_ends_at > datetime.utcnow():
        days = (tenant.trial_ends_at - datetime.utcnow()).days
        if days >= 1:
            params["subscription_data"]["trial_period_days"] = days
    session = stripe.checkout.Session.create(**params)
    return session["url"]


def change_or_checkout(db: Session, tenant: Tenant, plan: Plan) -> str:
    """Con suscripción viva cambia el precio (prorrateo); si no, abre un Checkout nuevo."""
    stripe = _stripe()
    sub_id = tenant.stripe_subscription_id
    if sub_id and (tenant.subscription_status or "") not in ("canceled", "incomplete_expired"):
        sub = stripe.Subscription.retrieve(sub_id)
        if sub.get("status") not in ("canceled", "incomplete_expired"):
            price_id = ensure_stripe_price(db, plan)
            item_id = sub["items"]["data"][0]["id"]
            updated = stripe.Subscription.modify(
                sub_id,
                items=[{"id": item_id, "price": price_id}],
                proration_behavior="create_prorations",
                metadata={"tenant_id": str(tenant.id), "plan_code": plan.code},
            )
            _apply_subscription(db, tenant, updated)
            db.commit()
            invalidate_tenant_cache(tenant.slug)
            return tenant_url(tenant.slug, "/app/empresa?seccion=suscripcion&pago=ok")
    return create_checkout(db, tenant, plan)


def create_portal(db: Session, tenant: Tenant) -> str:
    stripe = _stripe()
    if not tenant.stripe_customer_id:
        raise BillingError("La empresa aún no tiene suscripción.")
    s = stripe.billing_portal.Session.create(customer=tenant.stripe_customer_id,
                                             return_url=tenant_url(tenant.slug, "/app/empresa"))
    return s["url"]


# ─────────────────────────── webhooks ───────────────────────────

_SUB_STATUS = {
    "active": TENANT_ACTIVE,
    "trialing": TENANT_TRIAL,
    "past_due": TENANT_PAST_DUE,
    "unpaid": TENANT_SUSPENDED,
    "canceled": TENANT_CANCELLED,
    "incomplete": TENANT_PENDING,
    "incomplete_expired": TENANT_CANCELLED,
    "paused": TENANT_SUSPENDED,
}


def construct_event(payload: bytes, signature: str | None) -> dict[str, Any]:
    stripe = _stripe()
    secret = (settings.STRIPE_WEBHOOK_SECRET or "").strip()
    if not secret:
        raise BillingError("Falta STRIPE_WEBHOOK_SECRET")
    return stripe.Webhook.construct_event(payload, signature or "", secret)


def _tenant_for(db: Session, obj: dict[str, Any]) -> Optional[Tenant]:
    meta = obj.get("metadata") or {}
    tid = meta.get("tenant_id") or obj.get("client_reference_id")
    if tid:
        t = db.get(Tenant, tid)
        if t:
            return t
    cust = obj.get("customer")
    if cust:
        return db.query(Tenant).filter(Tenant.stripe_customer_id == cust).first()
    return None


def _plan_from_subscription(db: Session, sub: dict[str, Any]) -> Optional[Plan]:
    code = (sub.get("metadata") or {}).get("plan_code")
    if code:
        p = db.query(Plan).filter(Plan.code == code).first()
        if p:
            return p
    try:
        price_id = sub["items"]["data"][0]["price"]["id"]
    except (KeyError, IndexError, TypeError):
        return None
    return db.query(Plan).filter(Plan.stripe_price_id == price_id).first()


def _apply_subscription(db: Session, t: Tenant, sub: dict[str, Any]) -> None:
    t.stripe_subscription_id = sub.get("id") or t.stripe_subscription_id
    t.subscription_status = sub.get("status")
    t.status = _SUB_STATUS.get(sub.get("status") or "", t.status)
    end = sub.get("current_period_end") or ((sub.get("items") or {}).get("data") or [{}])[0].get("current_period_end")
    if end:
        t.current_period_end = datetime.utcfromtimestamp(int(end))
    plan = _plan_from_subscription(db, sub)
    if plan is not None:
        t.plan_id = plan.id


def handle_event(db: Session, event: dict[str, Any]) -> str:
    """Procesa un evento de Stripe (idempotente). Devuelve qué se hizo."""
    eid = event.get("id") or ""
    if eid and db.query(BillingEvent).filter(BillingEvent.stripe_event_id == eid).first():
        return "duplicado"
    etype = event.get("type") or ""
    obj = (event.get("data") or {}).get("object") or {}
    t = _tenant_for(db, obj)
    result = "ignorado"
    if t is not None:
        if etype == "checkout.session.completed":
            if obj.get("customer"):
                t.stripe_customer_id = obj["customer"]
            if obj.get("subscription"):
                t.stripe_subscription_id = obj["subscription"]
                try:
                    _apply_subscription(db, t, _stripe().Subscription.retrieve(obj["subscription"]))
                except Exception as exc:  # noqa: BLE001 — llegará el evento de suscripción
                    logger.warning("No se pudo leer la suscripción", extra_data={"error": str(exc)})
                    t.status = TENANT_ACTIVE
            result = "checkout"
        elif etype in ("customer.subscription.created", "customer.subscription.updated"):
            _apply_subscription(db, t, obj)
            result = f"suscripción {obj.get('status')}"
        elif etype == "customer.subscription.deleted":
            t.subscription_status = "canceled"
            t.status = TENANT_CANCELLED
            result = "baja"
        elif etype == "invoice.payment_failed":
            t.status = TENANT_PAST_DUE
            result = "impago"
        elif etype == "invoice.paid":
            if t.status in (TENANT_PAST_DUE, TENANT_SUSPENDED, TENANT_PENDING):
                t.status = TENANT_ACTIVE
            result = "pagada"
        invalidate_tenant_cache(t.slug)
    db.add(BillingEvent(stripe_event_id=eid or f"sin-id-{datetime.utcnow().timestamp()}", type=etype,
                        tenant_id=t.id if t else None, payload={"type": etype, "object_id": obj.get("id")}))
    db.commit()
    return result


def expire_trials(db: Session) -> int:
    """Pruebas vencidas sin suscripción → suspendidas."""
    now = datetime.utcnow()
    rows = (
        db.query(Tenant)
        .filter(Tenant.status == TENANT_TRIAL, Tenant.trial_ends_at.isnot(None), Tenant.trial_ends_at < now,
                Tenant.stripe_subscription_id.is_(None))
        .all()
    )
    for t in rows:
        t.status = TENANT_SUSPENDED
        invalidate_tenant_cache(t.slug)
    if rows:
        db.commit()
    return len(rows)
