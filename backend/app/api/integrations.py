"""Integraciones de la empresa: Google (OAuth web) y ficheros de ContaPlus."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_page_edit, require_page_view
from app.core.tenancy import require_tenant_id
from app.services import contaplus_files as CF
from app.services import integration_service as IS

router = APIRouter()


@router.get("")
def list_integrations(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    return {"integraciones": IS.integrations_summary(db)}


# ─────────────────────────── Google ───────────────────────────


@router.post("/google/conectar")
def google_connect(db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    import secrets

    from fastapi.responses import JSONResponse

    nonce = secrets.token_urlsafe(24)
    try:
        url = IS.google_authorize_url(require_tenant_id(), str(user.id),
                                      login_hint=user.email or "", browser_nonce=nonce)
    except IS.IntegrationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    resp = JSONResponse({"url": url})
    resp.set_cookie("cwp_google_nonce", nonce, max_age=600, httponly=True,
                    samesite="lax", secure=True)
    return resp


@router.delete("/google")
def google_disconnect(db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    return {"ok": IS.disconnect(db, IS.GOOGLE)}


class PrepararIn(BaseModel):
    nombre: Optional[str] = None
    demo: bool = False


@router.post("/google/preparar")
def google_prepare(data: PrepararIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    """Crea en el Drive de la empresa las carpetas, el registro maestro y las plantillas."""
    from app.models.mcp_server import McpServer
    from app.models.mcp_tool import McpTool
    from app.services.mcp_client import call_mcp_tool
    from app.services.tenant_service import current_org_name

    if IS.google_access_token(db) is None:
        raise HTTPException(status_code=400, detail="Conecta primero la cuenta de Google.")
    tool = db.query(McpTool).filter(McpTool.name == "google_preparar_espacio").first()
    server = db.get(McpServer, tool.server_id) if tool else None
    if server is None:
        server = db.query(McpServer).filter(McpServer.slug.ilike("%docs%")).first()
    if server is None:
        raise HTTPException(status_code=400, detail="La empresa no tiene el conector de Google Docs.")
    args = {"nombre_organizacion": data.nombre or current_org_name(), "demo": data.demo}
    ctx = IS.build_mcp_ctx(db, "google_preparar_espacio", server.slug)
    if ctx:
        args[IS.CTX_ARG] = ctx
    result = call_mcp_tool(server, "google_preparar_espacio", args)
    payload = result.get("data") if result.get("ok") else result
    if not isinstance(payload, dict) or not payload.get("ok"):
        err = (payload or {}).get("error") if isinstance(payload, dict) else None
        raise HTTPException(status_code=502, detail=str(err or result.get("error") or "Fallo al preparar Google"))
    return payload


# ─────────────────────────── ContaPlus ───────────────────────────


def _cf_error(exc: Exception) -> HTTPException:
    if isinstance(exc, FileNotFoundError):
        return HTTPException(status_code=404, detail="No encontrado")
    return HTTPException(status_code=400, detail=str(exc))


@router.get("/contaplus/empresas")
def contaplus_companies(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    return {"empresas": CF.list_companies(db)}


@router.post("/contaplus/empresas")
async def contaplus_upload(
    codigo: str = Form(...),
    nombre: str = Form(""),
    comunidad: str = Form(""),
    ficheros: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("config")),
):
    items = []
    total = 0
    for f in ficheros:
        data = await f.read(CF.MAX_UPLOAD_BYTES + 1 - total)
        total += len(data)
        if total > CF.MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="La subida supera 200 MB.")
        items.append((f.filename or "", data))
    try:
        return CF.save_company_files(db, codigo, items, nombre, comunidad)
    except CF.ContaPlusFilesError as exc:
        raise _cf_error(exc) from exc


class EmpresaCP(BaseModel):
    nombre: Optional[str] = None
    comunidad: Optional[str] = None


@router.patch("/contaplus/empresas/{codigo}")
def contaplus_update(codigo: str, data: EmpresaCP, db: Session = Depends(get_db),
                     user=Depends(require_page_edit("config"))):
    try:
        return CF.update_company(db, codigo, data.nombre, data.comunidad)
    except CF.ContaPlusFilesError as exc:
        raise _cf_error(exc) from exc


@router.delete("/contaplus/empresas/{codigo}")
def contaplus_delete(codigo: str, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    try:
        CF.delete_company(db, codigo)
    except CF.ContaPlusFilesError as exc:
        raise _cf_error(exc) from exc
    return {"ok": True}


@router.get("/contaplus/lotes")
def contaplus_batches(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    return {"lotes": CF.list_batches(db)}


@router.get("/contaplus/lotes/{codigo}/{lote}/descargar")
def contaplus_download(codigo: str, lote: str, estado: str = "pendientes", db: Session = Depends(get_db),
                       user=Depends(require_page_view("config"))):
    try:
        data = CF.batch_zip(db, codigo, lote, estado)
    except (CF.ContaPlusFilesError, FileNotFoundError) as exc:
        raise _cf_error(exc) from exc
    return Response(content=data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{codigo}-{lote}.zip"'})


@router.post("/contaplus/lotes/{codigo}/{lote}/importado")
def contaplus_mark_imported(codigo: str, lote: str, db: Session = Depends(get_db),
                            user=Depends(require_page_edit("config"))):
    try:
        return CF.mark_imported(db, codigo, lote)
    except (CF.ContaPlusFilesError, FileNotFoundError) as exc:
        raise _cf_error(exc) from exc


# ─────────────────────────── Odoo ───────────────────────────

ODOO_PROVIDER = "odoo"


def _odoo_out(integ) -> dict:
    meta = integ.meta if integ else {}
    return {"configurado": bool(integ and integ.data_enc),
            "url": meta.get("url"), "db": meta.get("db"),
            "usuario": meta.get("usuario"), "company_id": meta.get("company_id"),
            "estado": integ.status if integ else "sin_configurar"}


@router.get("/odoo")
def get_odoo(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == ODOO_PROVIDER).first()
    return _odoo_out(integ)


class OdooIn(BaseModel):
    url: str
    db: str
    usuario: str
    api_key: str
    company_id: Optional[int] = None


@router.put("/odoo")
def put_odoo(data: OdooIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.core.crypto import encrypt_json
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == ODOO_PROVIDER).first()
    if integ is None:
        integ = TenantIntegration(provider=ODOO_PROVIDER)
        db.add(integ)
    payload = {"url": data.url.rstrip("/"), "db": data.db, "usuario": data.usuario,
               "api_key": data.api_key, "company_id": data.company_id}
    integ.data_enc = encrypt_json(payload)
    integ.meta = {"url": payload["url"], "db": payload["db"],
                  "usuario": payload["usuario"], "company_id": payload["company_id"]}
    integ.status = "conectado"
    db.commit()
    return _odoo_out(integ)


@router.delete("/odoo")
def delete_odoo(db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == ODOO_PROVIDER).first()
    if integ:
        db.delete(integ)
        db.commit()
    return {"ok": True}


@router.post("/odoo/probar")
def test_odoo(data: OdooIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    import xmlrpc.client

    try:
        common = xmlrpc.client.ServerProxy(f"{data.url.rstrip('/')}/xmlrpc/2/common", allow_none=True)
        version = common.version()
        uid = common.authenticate(data.db, data.usuario, data.api_key, {})
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}
    if not uid:
        return {"ok": False, "error": "Autenticación rechazada por Odoo"}
    return {"ok": True, "version": version.get("server_version"), "uid": uid}


# ─────────────────────────── Devin (SWE-2) ───────────────────────────

DEVIN_PROVIDER = "devin"


def _devin_out(integ) -> dict:
    meta = (integ.meta or {}) if integ else {}
    return {"configurado": bool(integ and integ.data_enc),
            "api_url": meta.get("api_url"), "org_id": meta.get("org_id"),
            "modelo": meta.get("modelo"), "estado": integ.status if integ else "sin_configurar"}


@router.get("/devin")
def get_devin(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == DEVIN_PROVIDER).first()
    return _devin_out(integ)


class DevinIn(BaseModel):
    api_key: str
    org_id: Optional[str] = None
    api_url: str = "https://api.devin.ai"
    modelo: str = "swe"


@router.put("/devin")
def put_devin(data: DevinIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.utils.outbound_url import validate_outbound_url

    try:
        data.api_url = validate_outbound_url(data.api_url, allow_hosts={"api.devin.ai"})
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    from app.core.crypto import encrypt_json
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == DEVIN_PROVIDER).first()
    if integ is None:
        integ = TenantIntegration(provider=DEVIN_PROVIDER)
        db.add(integ)
    payload = {"api_url": data.api_url.rstrip("/"), "api_key": data.api_key,
               "org_id": data.org_id or "", "modelo": data.modelo or "swe"}
    integ.data_enc = encrypt_json(payload)
    integ.meta = {"api_url": payload["api_url"], "org_id": payload["org_id"], "modelo": payload["modelo"]}
    integ.status = "conectado"
    db.commit()
    return _devin_out(integ)


@router.delete("/devin")
def delete_devin(db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == DEVIN_PROVIDER).first()
    if integ:
        db.delete(integ)
        db.commit()
    return {"ok": True}


@router.post("/devin/probar")
def test_devin(data: DevinIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    import urllib.request as _req

    from app.utils.outbound_url import validate_outbound_url

    try:
        safe_url = validate_outbound_url(data.api_url, allow_hosts={"api.devin.ai"})
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    base = f"/v3/organizations/{data.org_id}" if data.org_id else "/v1"
    req = _req.Request(f"{safe_url}{base}/sessions?limit=1",
                       headers={"Authorization": f"Bearer {data.api_key}", "Accept": "application/json"})
    try:
        with _req.urlopen(req, timeout=30) as r:
            return {"ok": True, "status": r.status}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


# ─────────────────────────── Email (IMAP/SMTP) ───────────────────────────

EMAIL_PROVIDER = "email"
_EMAIL_META = ("imap_host", "imap_port", "smtp_host", "smtp_port", "usuario",
               "remitente", "nombre_remitente", "carpeta")


def _email_out(integ) -> dict:
    meta = (integ.meta or {}) if integ else {}
    out = {"configurado": bool(integ and integ.data_enc), "estado": integ.status if integ else "sin_configurar"}
    out.update({k: meta.get(k) for k in _EMAIL_META})
    return out


@router.get("/email")
def get_email(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == EMAIL_PROVIDER).first()
    return _email_out(integ)


class EmailIn(BaseModel):
    imap_host: str
    smtp_host: str
    usuario: str
    password: str
    imap_port: int = 993
    smtp_port: int = 587
    remitente: Optional[str] = None
    nombre_remitente: Optional[str] = None
    carpeta: str = "INBOX"


@router.put("/email")
def put_email(data: EmailIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.core.crypto import encrypt_json
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == EMAIL_PROVIDER).first()
    if integ is None:
        integ = TenantIntegration(provider=EMAIL_PROVIDER)
        db.add(integ)
    payload = {"imap_host": data.imap_host, "imap_port": data.imap_port,
               "smtp_host": data.smtp_host, "smtp_port": data.smtp_port,
               "usuario": data.usuario, "password": data.password,
               "remitente": data.remitente or data.usuario,
               "nombre_remitente": data.nombre_remitente or "", "carpeta": data.carpeta or "INBOX"}
    integ.data_enc = encrypt_json(payload)
    integ.meta = {k: v for k, v in payload.items() if k != "password"}
    integ.status = "conectado"
    db.commit()
    return _email_out(integ)


@router.delete("/email")
def delete_email(db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == EMAIL_PROVIDER).first()
    if integ:
        db.delete(integ)
        db.commit()
    return {"ok": True}


HIGGS_PROVIDER = "higgsfield"
_HIGGS_META = ("api_key_id", "base_url")


def _higgs_out(integ) -> dict:
    meta = (integ.meta or {}) if integ else {}
    out = {"configurado": bool(integ and integ.data_enc), "estado": integ.status if integ else "sin_configurar"}
    out.update({k: meta.get(k) for k in _HIGGS_META})
    return out


@router.get("/higgsfield")
def get_higgsfield(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == HIGGS_PROVIDER).first()
    return _higgs_out(integ)


class HiggsfieldIn(BaseModel):
    api_key_id: str
    api_key_secret: str
    base_url: str = "https://api.higgsfield.ai"


@router.put("/higgsfield")
def put_higgsfield(data: HiggsfieldIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.core.crypto import encrypt_json
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == HIGGS_PROVIDER).first()
    if integ is None:
        integ = TenantIntegration(provider=HIGGS_PROVIDER)
        db.add(integ)
    payload = {"api_key_id": data.api_key_id, "api_key_secret": data.api_key_secret,
               "base_url": (data.base_url or "https://api.higgsfield.ai").rstrip("/")}
    integ.data_enc = encrypt_json(payload)
    integ.meta = {"api_key_id": payload["api_key_id"], "base_url": payload["base_url"]}
    integ.status = "conectado"
    db.commit()
    return _higgs_out(integ)


@router.delete("/higgsfield")
def delete_higgsfield(db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    from app.models.tenant import TenantIntegration

    require_tenant_id()
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == HIGGS_PROVIDER).first()
    if integ:
        db.delete(integ)
        db.commit()
    return {"ok": True}


@router.post("/higgsfield/probar")
def test_higgsfield(data: HiggsfieldIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    import json as _json
    import urllib.error
    import urllib.request

    base = (data.base_url or "https://api.higgsfield.ai").rstrip("/")
    req = urllib.request.Request(
        f"{base}/requests/00000000-0000-0000-0000-000000000000/status",
        headers={"Authorization": f"Key {data.api_key_id}:{data.api_key_secret}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            r.read()
            return {"ok": True, "auth": "ok"}
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"ok": True, "auth": "ok"}
        return {"ok": False, "auth": f"HTTP {e.code}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "auth": str(exc)[:200]}


@router.post("/email/probar")
def test_email(data: EmailIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    import imaplib
    import smtplib
    import ssl

    out: dict = {"imap": None, "smtp": None}
    try:
        ctx = ssl.create_default_context()
        m = imaplib.IMAP4_SSL(data.imap_host, data.imap_port, ssl_context=ctx)
        m.login(data.usuario, data.password)
        m.logout()
        out["imap"] = "ok"
    except Exception as exc:  # noqa: BLE001
        out["imap"] = str(exc)[:200]
    try:
        ctx = ssl.create_default_context()
        if data.smtp_port == 465:
            s = smtplib.SMTP_SSL(data.smtp_host, data.smtp_port, context=ctx, timeout=20)
        else:
            s = smtplib.SMTP(data.smtp_host, data.smtp_port, timeout=20)
            s.starttls(context=ctx)
        s.login(data.usuario, data.password)
        s.quit()
        out["smtp"] = "ok"
    except Exception as exc:  # noqa: BLE001
        out["smtp"] = str(exc)[:200]
    return {"ok": out["imap"] == "ok" and out["smtp"] == "ok", **out}


# ─────────────────────────── Redes sociales (Instagram, TikTok, YouTube) ──
#
# Una cuenta por departamento (provider «red:slug-depto») o una cuenta de empresa
# compartida (provider «red»). Los MCP las reciben vía cwp_ctx.redes.


def _dept_or_400(db: Session, slug: Optional[str]) -> Optional[str]:
    if not slug or not slug.strip():
        return None
    from app.models.department import Department

    d = db.query(Department).filter(Department.slug == slug.strip().lower()).first()
    if d is None:
        raise HTTPException(status_code=404, detail="Departamento desconocido")
    return d.slug


@router.get("/redes")
def get_redes(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    require_tenant_id()
    return IS.redes_summary(db)


class InstagramIn(BaseModel):
    token: str
    app_secret: str = ""
    departamento: Optional[str] = None
    # Inicio de sesión unificado (token de Facebook «EAA…», usuario del sistema): id de la cuenta de IG
    ig_user_id: str = ""


@router.put("/redes/instagram")
def put_instagram(data: InstagramIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    """Valida el token de Instagram (lo canjea si es de corta duración) y lo guarda."""
    import httpx

    require_tenant_id()
    dept = _dept_or_400(db, data.departamento)
    token, expira = data.token.strip(), 60 * 86400
    if not token:
        raise HTTPException(status_code=400, detail="Falta el token de Instagram.")
    if data.app_secret:
        r = httpx.get("https://graph.instagram.com/access_token",
                      params={"grant_type": "ig_exchange_token", "client_secret": data.app_secret,
                              "access_token": token}, timeout=30)
        if r.status_code >= 400:
            raise HTTPException(status_code=400, detail=f"Instagram no canjeó el token: {r.text[:200]}")
        d = r.json()
        token, expira = d["access_token"], int(d.get("expires_in", expira))
    if token.startswith("EAA") or data.ig_user_id.strip():
        # Token de Facebook (apps nuevas de Meta): graph.facebook.com, sin caducidad
        fb = "https://graph.facebook.com/v25.0"
        ig_id = data.ig_user_id.strip()
        if not ig_id:
            r = httpx.get(f"{fb}/me/accounts", params={"fields": "instagram_business_account{id,username}",
                                                       "access_token": token}, timeout=30)
            ids = [p["instagram_business_account"]["id"] for p in (r.json().get("data", []) if r.status_code < 400 else [])
                   if p.get("instagram_business_account")]
            if not ids:
                raise HTTPException(status_code=400, detail="Token de Facebook: indica el id de la cuenta de Instagram "
                                    "(aparece en developers.facebook.com → API de Instagram → Generar tokens).")
            ig_id = ids[0]
        r = httpx.get(f"{fb}/{ig_id}", params={"fields": "id,username", "access_token": token}, timeout=30)
        if r.status_code >= 400:
            raise HTTPException(status_code=400, detail=f"Facebook rechazó el token: {r.text[:200]}")
        me = {"user_id": r.json()["id"], "username": r.json().get("username")}
        cred = {"access_token": token, "ig_user_id": str(me["user_id"]), "api": "https://graph.facebook.com",
                "login": "unificado"}
    else:
        r = httpx.get("https://graph.instagram.com/me",
                      params={"fields": "user_id,username,account_type", "access_token": token}, timeout=30)
        if r.status_code >= 400:
            raise HTTPException(status_code=400, detail=f"Instagram rechazó el token: {r.text[:200]}")
        me = r.json()
        cred = {"access_token": token, "ig_user_id": me.get("user_id"),
                "expira": (datetime.utcnow() + timedelta(seconds=expira)).isoformat()}
    integ = IS.save_red(db, "instagram", dept, cred, cuenta=str(me.get("username") or ""))
    return {"ok": True, "cuenta": me.get("username"), "ambito": dept or "empresa", "estado": integ.status}


class RedDeptIn(BaseModel):
    departamento: Optional[str] = None


@router.post("/redes/tiktok/iniciar")
def tiktok_iniciar(data: RedDeptIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    require_tenant_id()
    dept = _dept_or_400(db, data.departamento)
    try:
        url = IS.tiktok_authorize_url(require_tenant_id(), str(user.id), dept or "")
    except IS.IntegrationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"url": url, "departamento": dept}


class TikTokCompletarIn(BaseModel):
    url: str
    departamento: Optional[str] = None


@router.post("/redes/tiktok/completar")
def tiktok_completar(data: TikTokCompletarIn, db: Session = Depends(get_db),
                     user=Depends(require_page_edit("config"))):
    require_tenant_id()
    try:
        integ = IS.tiktok_exchange(db, require_tenant_id(), data.url)
    except IS.IntegrationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "ambito": integ.provider.split(":", 1)[-1] if ":" in integ.provider else "empresa"}


@router.post("/redes/youtube/conectar")
def youtube_conectar(data: RedDeptIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    """OAuth web de Google con los scopes «medios» (YouTube, Analytics, Search Console)."""
    import secrets

    from fastapi.responses import JSONResponse

    require_tenant_id()
    dept = _dept_or_400(db, data.departamento)
    nonce = secrets.token_urlsafe(24)
    try:
        url = IS.google_authorize_url(require_tenant_id(), str(user.id), login_hint=user.email or "",
                                      browser_nonce=nonce, provider="youtube",
                                      scopes=IS.GOOGLE_MEDIOS_SCOPES, dept_slug=dept or "")
    except IS.IntegrationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    resp = JSONResponse({"url": url, "departamento": dept})
    resp.set_cookie("cwp_google_nonce", nonce, max_age=600, httponly=True,
                    samesite="lax", secure=True)
    return resp


@router.delete("/redes/{red}")
def delete_red(red: str, departamento: Optional[str] = None, db: Session = Depends(get_db),
               user=Depends(require_page_edit("config"))):
    require_tenant_id()
    if red not in IS.REDES:
        raise HTTPException(status_code=404, detail="Red desconocida")
    dept = _dept_or_400(db, departamento)
    ok = IS.disconnect(db, IS.red_provider(red, dept))
    return {"ok": ok}
