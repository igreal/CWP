"""Integraciones por empresa (Google Workspace/Gmail) y contexto para los MCP compartidos.

Los conectores de Gmail, Sheets, Docs y ContaPlus son servicios únicos de la plataforma.
Cada llamada lleva el argumento oculto ``cwp_ctx`` con la empresa y, si la tool es de
Google, un token de acceso vigente de la cuenta que esa empresa conectó. El modelo no ve
ni puede fijar ese argumento: se elimina lo que envíe y se inyecta aquí.
"""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional
from urllib.parse import urlencode

from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import decrypt_json, encrypt_json
from app.core.logger import get_logger
from app.core.tenancy import current_department_id, current_tenant_id
from app.models.tenant import Tenant, TenantIntegration

logger = get_logger(__name__)

CTX_ARG = "cwp_ctx"
GOOGLE = "google"
GOOGLE_SCOPES = [
    "openid",
    "email",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive",
]
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
_GOOGLE_TOOL_PREFIXES = ("gmail_", "sheets_", "docs_", "drive_", "google_")
_STATE_AUD = "cwp-google-oauth"

# Redes sociales: una cuenta por departamento (provider «red:slug-depto») o una cuenta
# de empresa compartida (provider «red»). Los MCP las reciben en cwp_ctx.redes.
REDES = ("instagram", "tiktok", "youtube")
GOOGLE_MEDIOS_SCOPES = [
    "openid",
    "email",
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
]
_RED_SERVER_KEYS = ("meta", "tiktok", "youtube")
_RED_TOOL_PREFIXES = ("ig_", "tt_", "yt_")


class IntegrationError(RuntimeError):
    pass


# ─────────────────────────── contexto MCP ───────────────────────────


def tool_accepts_ctx(input_schema: Any) -> bool:
    if not isinstance(input_schema, dict):
        return False
    props = input_schema.get("properties") or {}
    return isinstance(props, dict) and CTX_ARG in props


def _is_google_tool(tool_name: str, server_slug: str = "") -> bool:
    name = (tool_name or "").lower()
    slug = (server_slug or "").lower()
    return name.startswith(_GOOGLE_TOOL_PREFIXES) or any(k in slug for k in ("gmail", "sheets", "docs", "google"))


def build_mcp_ctx(db: Session, tool_name: str, server_slug: str = "", agente: str = "") -> Optional[str]:
    """JSON de ``cwp_ctx`` para la empresa actual (None fuera de contexto de empresa)."""
    tid = current_tenant_id()
    if not tid:
        return None
    tenant = db.get(Tenant, tid)
    if tenant is None:
        return None
    legacy = (tenant.settings or {}).get("storage_prefix", None) == ""
    ctx: dict[str, Any] = {"tenant": tenant.slug, "tenant_id": str(tenant.id), "legacy": legacy, "google": None}
    dept = current_department_id()
    if dept:
        ctx["dept"] = dept
    if agente:
        ctx["agente"] = agente
    if _is_google_tool(tool_name, server_slug):
        try:
            tok = google_access_token(db)
        except IntegrationError as exc:
            logger.warning("Token de Google no disponible", extra_data={"tenant": tenant.slug, "error": str(exc)})
            tok = None
        if tok:
            ctx["google"] = {"token": tok}
    name = (tool_name or "").lower()
    if name.startswith("m365_") or name.startswith("jira_"):
        ctx.update(_spider_ctx(db, name))
    if name.startswith("odoo_") or "odoo" in (server_slug or "").lower():
        ctx["odoo"] = _odoo_ctx(db, tenant.id)
    if name.startswith("devin_") or "devin" in (server_slug or "").lower():
        ctx["devin"] = _provider_ctx(db, "devin", ("api_url", "api_key", "org_id", "modelo"))
    if name.startswith("email_") or "email" in (server_slug or "").lower():
        ctx["email"] = _provider_ctx(db, "email", ("imap_host", "imap_port", "smtp_host", "smtp_port",
                                                 "usuario", "password", "remitente",
                                                 "nombre_remitente", "carpeta"))
    if name.startswith("hf_") or "higgsfield" in (server_slug or "").lower():
        ctx["higgsfield"] = _provider_ctx(db, "higgsfield", ("api_key_id", "api_key_secret", "base_url"))
    slug_l = (server_slug or "").lower()
    if name.startswith(_RED_TOOL_PREFIXES) or any(k in slug_l for k in _RED_SERVER_KEYS):
        dept_slug = _current_dept_slug(db)
        redes = _redes_ctx(db, dept_slug)
        if redes:
            ctx["redes"] = redes
    return json.dumps(ctx, ensure_ascii=False)


def _current_dept_slug(db: Session) -> Optional[str]:
    """Slug del departamento del contexto (``dept`` en cwp_ctx viaja como id)."""
    from app.models.department import Department

    dept_id = current_department_id()
    if not dept_id:
        return None
    d = db.get(Department, dept_id)
    return d.slug if d else None


def _redes_ctx(db: Session, dept_slug: Optional[str]) -> dict[str, Any]:
    """Credenciales de redes del departamento (o de empresa) listas para los MCP.

    Cada bloque lleva un ``access_token`` vigente; si está a punto de caducar se renueva
    aquí y se persiste, de modo que el conector no necesita escribir credenciales.
    """
    out: dict[str, Any] = {}
    for red in REDES:
        integ = get_red_integration(db, red, dept_slug)
        if integ is None or not integ.data_enc:
            continue
        try:
            data = decrypt_json(integ.data_enc) or {}
        except Exception:  # noqa: BLE001
            continue
        try:
            data = _refresh_red(db, red, integ, data)
        except Exception as exc:  # noqa: BLE001 — sin token renovado el MCP responderá error claro
            logger.warning("No se pudo renovar token de red social",
                           extra_data={"red": red, "error": str(exc)[:200]})
        if data.get("access_token"):
            out[red] = {k: v for k, v in data.items() if k != "refresh_token" and not k.startswith("_")}
    return out


def _provider_ctx(db: Session, provider: str, keys: tuple[str, ...]) -> Optional[dict[str, Any]]:
    """Credenciales de tenant_integrations descifradas → bloque del cwp_ctx."""
    try:
        integ = db.query(TenantIntegration).filter(
            TenantIntegration.provider == provider).first()
    except Exception:  # noqa: BLE001
        integ = None
    if not integ or not integ.data_enc:
        return None
    try:
        raw = decrypt_json(integ.data_enc) or {}
    except Exception:  # noqa: BLE001
        return None
    return {k: raw.get(k) for k in keys}


def _odoo_ctx(db: Session, tenant_id: str) -> Optional[dict[str, Any]]:
    """Credenciales Odoo de la empresa (tenant_integrations provider=odoo), descifradas.

    Una empresa CWP = una empresa Odoo: company_id fija el filtro de datos.
    """
    try:
        integ = db.query(TenantIntegration).filter(
            TenantIntegration.provider == "odoo").first()
    except Exception:  # noqa: BLE001
        integ = None
    if not integ or not integ.data_enc:
        return None
    try:
        raw = decrypt_json(integ.data_enc) or {}
    except Exception:  # noqa: BLE001
        return None
    return {"url": raw.get("url"), "db": raw.get("db"), "usuario": raw.get("usuario"),
            "api_key": raw.get("api_key"), "company_id": raw.get("company_id")}


def _spider_ctx(db: Session, tool_name: str) -> dict[str, Any]:
    """CWP Spider: token de Graph (corta duración) o cabecera de Jira de la empresa para sus MCP."""
    from app.services.discovery.sources.credentials import JIRA, M365, get_credentials

    out: dict[str, Any] = {}
    try:
        if tool_name.startswith("m365_"):
            creds = get_credentials(db, M365)
            if creds:
                from app.services.discovery.sources.m365 import app_token

                out["m365"] = {"token": app_token(creds), "buzones": creds.get("buzones_permitidos") or []}
        else:
            creds = get_credentials(db, JIRA)
            if creds:
                import base64

                if creds.get("pat"):
                    auth = f"Bearer {creds['pat']}"
                else:
                    raw = f"{creds.get('email', '')}:{creds.get('api_token', '')}".encode()
                    auth = "Basic " + base64.b64encode(raw).decode()
                out["jira"] = {"base_url": str(creds["base_url"]).rstrip("/"), "auth": auth,
                               "cloud": not creds.get("pat")}
    except Exception as exc:  # noqa: BLE001 — sin credenciales la tool responde un error claro
        logger.warning("Credenciales de Spider no disponibles para MCP", extra_data={"error": str(exc)})
    return out


def apply_ctx(db: Session, tool: Any, server: Any, tool_name: str, args: dict[str, Any], agente: str = "") -> dict[str, Any]:
    """Quita cualquier ``cwp_ctx`` enviado por el modelo e inyecta el de la empresa si la tool lo admite."""
    out = {k: v for k, v in (args or {}).items() if k != CTX_ARG}
    schema = getattr(tool, "input_schema", None) if tool is not None else None
    if db is not None and tool_accepts_ctx(schema):
        ctx = build_mcp_ctx(db, tool_name, getattr(server, "slug", ""), agente)
        if ctx:
            out[CTX_ARG] = ctx
    return out


# ─────────────────────────── Google OAuth (web) ───────────────────────────


def google_oauth_enabled() -> bool:
    return bool(settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET)


def google_redirect_uri() -> str:
    from app.services.tenant_service import platform_url

    return platform_url("/api/public/google/callback")


def _sign_state(tenant_id: str, user_id: str, browser_nonce: str = "",
                provider: str = GOOGLE, dept_slug: str = "") -> str:
    from app.core.security import store_oauth_state

    nonce = uuid.uuid4().hex
    store_oauth_state(nonce, provider)
    payload = {
        "tid": str(tenant_id),
        "uid": str(user_id),
        "n": nonce,
        "bn": browser_nonce,
        "prov": provider,
        "dpt": dept_slug,
        "aud": _STATE_AUD,
        "exp": int(time.time()) + 600,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def verify_state(state: str) -> dict[str, Any]:
    from app.core.security import consume_oauth_state

    try:
        data = jwt.decode(state, settings.JWT_SECRET, algorithms=["HS256"], audience=_STATE_AUD)
    except JWTError as exc:
        raise IntegrationError("Enlace de autorización no válido o caducado.") from exc
    if not consume_oauth_state(str(data.get("n") or ""), str(data.get("prov") or GOOGLE)):
        raise IntegrationError("Este enlace de autorización ya se usó o caducó.")
    return data


def google_authorize_url(tenant_id: str, user_id: str, login_hint: str = "",
                         browser_nonce: str = "", provider: str = GOOGLE,
                         scopes: Optional[list[str]] = None, dept_slug: str = "") -> str:
    if not google_oauth_enabled():
        raise IntegrationError("La plataforma no tiene configurado el cliente OAuth de Google.")
    params = {
        "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
        "redirect_uri": google_redirect_uri(),
        "response_type": "code",
        "scope": " ".join(scopes or GOOGLE_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": _sign_state(tenant_id, user_id, browser_nonce, provider, dept_slug),
    }
    if login_hint:
        params["login_hint"] = login_hint
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def _http_post(url: str, data: dict[str, Any], servicio: str = "Google") -> dict[str, Any]:
    import httpx

    resp = httpx.post(url, data=data, timeout=20)
    try:
        body = resp.json()
    except ValueError:
        body = {"error": resp.text[:200]}
    if resp.status_code >= 400:
        raise IntegrationError(f"{servicio} respondió {resp.status_code}: {body.get('error_description') or body.get('error')}")
    return body


def _email_from_id_token(id_token: str) -> Optional[str]:
    try:
        return jwt.get_unverified_claims(id_token).get("email")
    except Exception:  # noqa: BLE001
        return None


def exchange_code(db: Session, code: str, provider: str = GOOGLE) -> TenantIntegration:
    """Canjea el código OAuth y guarda los tokens cifrados (en la empresa del contexto)."""
    body = _http_post(
        GOOGLE_TOKEN_URL,
        {
            "code": code,
            "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
            "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
            "redirect_uri": google_redirect_uri(),
            "grant_type": "authorization_code",
        },
    )
    integ = get_integration(db, provider)
    previous = decrypt_json(integ.data_enc) if integ and integ.data_enc else {}
    refresh = body.get("refresh_token") or previous.get("refresh_token")
    if not refresh:
        raise IntegrationError("Google no devolvió un refresh token. Revoca el acceso de CWP en tu cuenta y repite.")
    data = {
        "refresh_token": refresh,
        "access_token": body.get("access_token"),
        "expires_at": time.time() + int(body.get("expires_in") or 3600) - 60,
        "scope": body.get("scope"),
    }
    account = _email_from_id_token(body.get("id_token") or "")
    if integ is None:
        integ = TenantIntegration(provider=provider)
        db.add(integ)
    integ.status = "conectado"
    integ.account = account or integ.account
    integ.data_enc = encrypt_json(data)
    integ.connected_at = datetime.utcnow()
    db.commit()
    db.refresh(integ)
    return integ


def get_integration(db: Session, provider: str) -> Optional[TenantIntegration]:
    return db.query(TenantIntegration).filter(TenantIntegration.provider == provider).first()


def oauth_access_token(db: Session, provider: str) -> Optional[str]:
    """Token de acceso vigente de una integración Google (renueva y persiste si caducó)."""
    integ = get_integration(db, provider)
    if integ is None or integ.status != "conectado" or not integ.data_enc:
        return None
    data = decrypt_json(integ.data_enc) or {}
    if data.get("access_token") and float(data.get("expires_at") or 0) > time.time():
        return data["access_token"]
    if not google_oauth_enabled():
        raise IntegrationError("Cliente OAuth de Google no configurado en la plataforma.")
    try:
        body = _http_post(
            GOOGLE_TOKEN_URL,
            {
                "refresh_token": data.get("refresh_token"),
                "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
                "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
                "grant_type": "refresh_token",
            },
        )
    except IntegrationError:
        integ.status = "error"
        db.commit()
        raise
    data["access_token"] = body.get("access_token")
    data["expires_at"] = time.time() + int(body.get("expires_in") or 3600) - 60
    integ.data_enc = encrypt_json(data)
    db.commit()
    return data["access_token"]


def google_access_token(db: Session) -> Optional[str]:
    return oauth_access_token(db, GOOGLE)


def disconnect(db: Session, provider: str) -> bool:
    integ = get_integration(db, provider)
    if integ is None:
        return False
    data = decrypt_json(integ.data_enc) if integ.data_enc else {}
    if data.get("refresh_token") and (provider == GOOGLE or provider.startswith("youtube")):
        try:
            _http_post(GOOGLE_REVOKE_URL, {"token": data["refresh_token"]})
        except Exception:  # noqa: BLE001
            pass
    db.delete(integ)
    db.commit()
    return True


# ─────────────────────────── redes sociales (cuenta por departamento o por empresa) ──


def red_provider(red: str, dept_slug: Optional[str] = None) -> str:
    """Provider de tenant_integrations: «instagram:buceo» por departamento, «instagram» de empresa."""
    return f"{red}:{dept_slug}" if dept_slug else red


def get_red_integration(db: Session, red: str, dept_slug: Optional[str] = None) -> Optional[TenantIntegration]:
    """Integración del departamento; si no hay, la de empresa (cuenta compartida)."""
    if dept_slug:
        integ = get_integration(db, red_provider(red, dept_slug))
        if integ is not None:
            return integ
    return get_integration(db, red)


def _refresh_red(db: Session, red: str, integ: TenantIntegration, data: dict[str, Any]) -> dict[str, Any]:
    """Renueva el access_token si caduca pronto y persiste la integración."""
    import httpx

    expira = data.get("expira")
    try:
        quedan = (datetime.fromisoformat(str(expira)).replace(tzinfo=None) - datetime.utcnow()) if expira else None
    except (TypeError, ValueError):
        quedan = None
    if red == "instagram" and data.get("access_token") and quedan is not None and quedan.days < 15:
        r = httpx.get("https://graph.instagram.com/refresh_access_token",
                      params={"grant_type": "ig_refresh_token",
                              "access_token": data["access_token"]}, timeout=30)
        d = r.json()
        if r.status_code < 400 and d.get("access_token"):
            data["access_token"] = d["access_token"]
            data["expira"] = (datetime.utcnow() + timedelta(seconds=int(d.get("expires_in", 5184000)))).isoformat()
            integ.data_enc = encrypt_json(data)
            db.commit()
    elif red == "tiktok" and data.get("refresh_token") and quedan is not None and quedan.days < 1:
        d = _http_post("https://open.tiktokapis.com/v2/oauth/token/",
                       {"client_key": data.get("client_key") or settings.TIKTOK_CLIENT_KEY,
                        "client_secret": data.get("client_secret") or settings.TIKTOK_CLIENT_SECRET,
                        "grant_type": "refresh_token",
                        "refresh_token": data["refresh_token"]}, servicio="TikTok")
        if d.get("access_token"):
            data["access_token"] = d["access_token"]
            data["refresh_token"] = d.get("refresh_token") or data["refresh_token"]
            data["expira"] = (datetime.utcnow() + timedelta(seconds=int(d.get("expires_in", 86400)))).isoformat()
            integ.data_enc = encrypt_json(data)
            db.commit()
    elif red == "youtube" and data.get("refresh_token"):
        tok = data.get("access_token")
        if not tok or float(data.get("expires_at") or 0) <= time.time():
            body = _http_post(GOOGLE_TOKEN_URL, {
                "refresh_token": data["refresh_token"],
                "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
                "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
                "grant_type": "refresh_token",
            })
            data["access_token"] = body.get("access_token")
            data["expires_at"] = time.time() + int(body.get("expires_in") or 3600) - 60
            integ.data_enc = encrypt_json(data)
            db.commit()
    return data


def _red_out(integ: Optional[TenantIntegration]) -> dict[str, Any]:
    if integ is None:
        return {"configurado": False, "estado": "sin_configurar"}
    meta = integ.meta or {}
    return {"configurado": bool(integ.data_enc), "estado": integ.status or "conectado",
            "cuenta": integ.account or meta.get("cuenta") or meta.get("username"),
            "expira": meta.get("expira"), "conectado_en": integ.connected_at.isoformat() if integ.connected_at else None}


def save_red(db: Session, red: str, dept_slug: Optional[str], data: dict[str, Any],
             cuenta: str = "", meta: Optional[dict[str, Any]] = None) -> TenantIntegration:
    integ = get_integration(db, red_provider(red, dept_slug))
    if integ is None:
        integ = TenantIntegration(provider=red_provider(red, dept_slug))
        db.add(integ)
    integ.data_enc = encrypt_json(data)
    integ.status = "conectado"
    integ.account = cuenta or integ.account
    m = dict(meta or {})
    if cuenta:
        m["cuenta"] = cuenta
    if data.get("expira"):
        m["expira"] = data["expira"]
    integ.meta = m
    integ.connected_at = datetime.utcnow()
    db.commit()
    db.refresh(integ)
    return integ


TIKTOK_SCOPES = "user.info.basic,video.publish,video.upload,video.list"
TIKTOK_AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TIKTOK_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"


def tiktok_oauth_enabled() -> bool:
    return bool(settings.TIKTOK_CLIENT_KEY and settings.TIKTOK_CLIENT_SECRET and settings.TIKTOK_REDIRECT_URI)


def tiktok_authorize_url(tenant_id: str, user_id: str, dept_slug: str = "") -> str:
    if not tiktok_oauth_enabled():
        raise IntegrationError("Faltan TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET o TIKTOK_REDIRECT_URI en la plataforma.")
    params = {
        "client_key": settings.TIKTOK_CLIENT_KEY,
        "scope": TIKTOK_SCOPES,
        "response_type": "code",
        "redirect_uri": settings.TIKTOK_REDIRECT_URI,
        "state": _sign_state(tenant_id, user_id, "", "tiktok", dept_slug),
    }
    return f"{TIKTOK_AUTH_URL}?{urlencode(params)}"


def tiktok_exchange(db: Session, tenant_id: str, url: str) -> TenantIntegration:
    """Canjea el código de la URL de retorno de TikTok y guarda el token cifrado."""
    from urllib.parse import parse_qs, urlparse

    q = parse_qs(urlparse((url or "").strip()).query)
    state = (q.get("state") or [""])[0]
    data = verify_state(state)
    if str(data.get("prov")) != "tiktok" or str(data.get("tid")) != str(tenant_id):
        raise IntegrationError("La URL de retorno no corresponde a esta empresa.")
    code = (q.get("code") or [""])[0]
    if not code:
        raise IntegrationError(f"TikTok no devolvió código: {q.get('error_description') or q}")
    d = _http_post(TIKTOK_TOKEN_URL,
                   {"client_key": settings.TIKTOK_CLIENT_KEY,
                    "client_secret": settings.TIKTOK_CLIENT_SECRET,
                    "code": code, "grant_type": "authorization_code",
                    "redirect_uri": settings.TIKTOK_REDIRECT_URI},
                   servicio="TikTok")
    if not d.get("access_token"):
        raise IntegrationError(f"TikTok no dio el token: {d}")
    dept_slug = str(data.get("dpt") or "") or None
    cred = {
        "access_token": d["access_token"],
        "refresh_token": d.get("refresh_token"),
        "open_id": d.get("open_id"),
        "scope": d.get("scope"),
        "client_key": settings.TIKTOK_CLIENT_KEY,
        "client_secret": settings.TIKTOK_CLIENT_SECRET,
        "expira": (datetime.utcnow() + timedelta(seconds=int(d.get("expires_in", 86400)))).isoformat(),
    }
    return save_red(db, "tiktok", dept_slug, cred, cuenta=str(d.get("open_id") or ""))


def redes_summary(db: Session) -> dict[str, Any]:
    """Estado de cada red a nivel empresa y por departamento."""
    from app.models.department import Department

    depts = db.query(Department).order_by(Department.sort_order, Department.slug).all()
    out: dict[str, Any] = {"departamentos": [{"slug": d.slug, "nombre": d.name} for d in depts], "redes": {}}
    for red in REDES:
        entradas: dict[str, Any] = {"empresa": _red_out(get_integration(db, red))}
        for d in depts:
            entradas[d.slug] = _red_out(get_integration(db, red_provider(red, d.slug)))
        out["redes"][red] = entradas
    return out


def integrations_summary(db: Session) -> list[dict[str, Any]]:
    integ = get_integration(db, GOOGLE)
    return [
        {
            "provider": GOOGLE,
            "nombre": "Google (Gmail, Sheets, Docs, Drive)",
            "disponible": google_oauth_enabled(),
            "estado": integ.status if integ else "desconectado",
            "cuenta": integ.account if integ else None,
            "conectado_en": integ.connected_at.isoformat() if integ and integ.connected_at else None,
        },
        {
            "provider": "contaplus",
            "nombre": "ContaPlus (ficheros DBF por comunidad)",
            "disponible": True,
            "estado": "ficheros",
            "cuenta": None,
            "conectado_en": None,
        },
    ]
