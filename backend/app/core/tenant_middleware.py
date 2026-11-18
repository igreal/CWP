"""Resolución de la empresa de cada petición.

Orden:
1. Subdominio de CWP_BASE_DOMAIN (acme.cognitionworkers.com → «acme»).
2. Cabecera X-CWP-Tenant (si CWP_ALLOW_TENANT_HEADER; desarrollo y API).
3. Dominio raíz de la plataforma o subdominio reservado → sin empresa (web pública,
   alta, superadmin, webhooks).
4. Cualquier otro host (localhost, IP, dominio propio de una instalación) → empresa
   por defecto (CWP_DEFAULT_TENANT), si está configurada.

Una empresa que no existe → 404. Empresa suspendida o cancelada → 402 salvo en
autenticación y suscripción (para que pueda pagar y reactivarse).
"""
from __future__ import annotations

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings
from app.core.tenancy import reset_current_tenant, set_current_tenant

# Rutas que funcionan aunque la empresa no esté al corriente de pago
_ALWAYS_ALLOWED = ("/api/auth/", "/api/tenant/billing", "/api/tenant/info", "/health")


def _cookie(raw: str, name: str) -> str | None:
    for part in (raw or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == name and v:
            return v.strip()
    return None


class TenantMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        from app.core.database import SessionLocal
        from app.core.tenancy import system_scope
        from app.services.tenant_service import get_tenant_ref, slug_from_host

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        host = headers.get("x-forwarded-host") or headers.get("host") or ""
        path = scope.get("path", "")

        slug, platform_host = slug_from_host(host)
        # CWP 5.0: el superadmin cambia de empresa con la cabecera o la cookie cwp_tenant
        # (la pertenencia se comprueba después: quien no sea miembro ni superadmin recibe 403).
        chosen_header = headers.get("x-cwp-tenant")
        chosen_cookie = _cookie(headers.get("cookie", ""), "cwp_tenant")
        source = "host" if slug is not None else None
        if slug is None and settings.CWP_ALLOW_TENANT_HEADER and (chosen_header or chosen_cookie):
            slug = (chosen_header or chosen_cookie).strip().lower()
            source = "header" if chosen_header else "cookie"
        elif slug is None and not platform_host:
            slug = (settings.CWP_DEFAULT_TENANT or "").strip().lower() or None
            source = "default" if slug else None
            if slug is None:
                # Instalación monoempresa sin empresa por defecto (CWP10 local):
                # con exactamente una empresa utilizable, las peticiones van a ella.
                with system_scope():
                    db = SessionLocal()
                    try:
                        from app.services.tenant_service import all_tenants

                        usable = all_tenants(db, usable_only=True)
                    finally:
                        db.close()
                if len(usable) == 1:
                    slug = usable[0].slug
                    source = "default"

        def _lookup(tenant_slug: str):
            with system_scope():
                db = SessionLocal()
                try:
                    return get_tenant_ref(db, tenant_slug)
                finally:
                    db.close()

        ref = None
        if slug:
            ref = _lookup(slug)
            if source == "cookie" and (ref is None or not ref.usable):
                # Cookie obsoleta (empresa borrada/cancelada): caer a la empresa por
                # defecto en vez de dejar la UI bloqueada con un 404/402 permanente.
                default_slug = (settings.CWP_DEFAULT_TENANT or "").strip().lower()
                if default_slug and default_slug != slug:
                    fallback = _lookup(default_slug)
                    if fallback is not None and fallback.usable:
                        slug, ref, source = default_slug, fallback, "default"
            if ref is None:
                resp = JSONResponse({"detail": "Empresa no encontrada", "code": "tenant_not_found"}, status_code=404)
                await resp(scope, receive, send)
                return
            if not ref.usable and path.startswith("/api/") and not path.startswith(_ALWAYS_ALLOWED):
                resp = JSONResponse(
                    {"detail": "La suscripción de la empresa no está activa", "code": "tenant_inactive",
                     "status": ref.status},
                    status_code=402,
                )
                await resp(scope, receive, send)
                return

        scope.setdefault("state", {})
        scope["state"]["tenant"] = ref
        token = set_current_tenant(ref.id if ref else None)
        try:
            await self.app(scope, receive, send)
        finally:
            reset_current_tenant(token)
