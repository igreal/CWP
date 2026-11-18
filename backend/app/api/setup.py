"""Onboarding de CWP 8.0 — la plataforma nace vacía y el wizard la deja lista.

Endpoints PÚBLICOS solo mientras falte el primer super_admin (o ninguna
empresa utilizable). En cuanto existe uno, todo el módulo se bloquea.

  GET  /api/setup/estado        → ¿falta configuración? qué falta exactamente
  POST /api/setup               → crea empresa + admin + registra MCPs + Mini-yo
  GET  /api/setup/prompt-cwpkg  → prompt descargable para generar un .cwpkg
"""
from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenancy import system_scope
from app.models.tenant import Tenant
from app.models.user import User
from app.utils.role_helpers import has_admin_users

router = APIRouter()

_SLUG = re.compile(r"[^a-z0-9]+")


def _estado(db: Session) -> dict:
    tiene_admin = has_admin_users(db)
    empresa = db.query(Tenant).first() is not None
    return {"necesita": not (tiene_admin and empresa),
            "tiene_admin": tiene_admin, "tiene_empresa": empresa}


class SetupIn(BaseModel):
    nombre_empresa: str
    denominacion_comercial: Optional[str] = None
    email: EmailStr
    password: str
    nombre: str = "Administrador"
    apellidos: str = ""


def _slug(s: str) -> str:
    return _SLUG.sub("-", s.strip().lower()).strip("-")[:60] or "empresa"


def _register_mcps(db: Session, tenant_id: str) -> int:
    """Registra los conectores MCP incluidos en el docker para la empresa nueva."""
    import uuid
    from app.models.mcp_server import McpServer

    builtin = [
        ("utils", "Utilidades CWP (docs, ficheros, workspace DB)", "utilidades", "utils", "mcp-utils", 8105),
        ("mcp-email", "Email (IMAP/SMTP)", "comms", "email", "mcp-email", 8127),
        ("mcp-odoo", "Odoo (ERP · CRM · Facturación · Compras · Marketing)", "erp", "odoo", "mcp-odoo", 8125),
        ("mcp-devin", "Devin (agente SWE)", "coding", "devin", "mcp-devin", 8126),
        ("mcp-higgsfield", "Higgsfield (vídeo/imagen IA)", "media", "higgsfield", "mcp-higgsfield", 8130),
        ("mcp-insight", "Insight CWP (previsiones, riesgo, coste)", "gobierno", "insight", "mcp-insight", 8135),
    ]
    n = 0
    for slug, name, domain, accent, host, port in builtin:
        if db.query(McpServer).filter(McpServer.slug == slug).first():
            continue
        db.add(McpServer(id=uuid.uuid4(), tenant_id=tenant_id, slug=slug, name=name,
                         domain=domain, accent=accent, host=host, port=port, path="/sse",
                         tls=False, status="activo", simulated=False))
        n += 1
    return n


def _create_comms(db: Session, tenant_id: str) -> None:
    """Agente dedicado a la comunicación: cuida el sitio web de la empresa."""
    from app.services.agent_catalog_service import create_agent

    create_agent(db, {
        "name": "Comunicación", "icon": "📡", "type": "own", "mode": "reactive",
        "mission": (
            "Eres el agente de comunicación de la empresa: mantienes el sitio web "
            "corporativo (tools web_*) — publicas y actualizas páginas, redactas el "
            "contenido a partir del conocimiento y los documentos de la empresa."
        ),
        "reglas": ["Toda página publicada debe estar en español correcto y tono corporativo.",
                   "Antes de borrar un fichero del sitio, pide confirmación al usuario."],
        "response_config": {"lazy_tools": True},
    })


def _create_miniyo(db: Session, tenant_id: str, user: User) -> None:
    from app.services.agent_catalog_service import create_agent

    nombre = f"Mini-yo de {user.first_name or user.email.split('@')[0]}"
    create_agent(db, {
        "name": nombre, "icon": "🐣", "type": "own", "mode": "reactive",
        "mission": (
            "Eres el Mini-yo personal del usuario: su representante dentro de CWP. "
            "Usas todos los conectores concedidos (documentos, workspace DB, email, "
            "Odoo, Devin) para ejecutar encargos del usuario y coordinar a los demás "
            "agentes. Hablas en primera persona del usuario cuando actúas en su nombre."
        ),
        "reglas": [
            "Antes de decir que no puedes algo, busca la tool que lo hace con buscar_tools.",
            "Los efectos externos (email, Odoo, Devin) se ejecutan con las tools correspondientes.",
        ],
        "response_config": {"lazy_tools": True},
        "owner_user_id": str(user.id),
        "owner": {"user_id": str(user.id)},
    })


@router.get("/estado")
def estado(db: Session = Depends(get_db)):
    return _estado(db)


@router.post("")
def setup(data: SetupIn, db: Session = Depends(get_db)):
    from app.core.security import get_password_hash
    from app.services.tenant_service import create_tenant

    if has_admin_users(db) and db.query(Tenant).first():
        raise HTTPException(403, "La plataforma ya está configurada")

    slug = _slug(data.nombre_empresa)
    if db.query(Tenant).filter(Tenant.slug == slug).first():
        raise HTTPException(400, f"Ya existe la empresa «{slug}»")

    tenant = create_tenant(
        db, slug=slug, name=data.denominacion_comercial or data.nombre_empresa,
        status="active", owner_email=data.email,
        owner_password_hash=get_password_hash(data.password),
        owner_first_name=data.nombre, owner_last_name=data.apellidos,
    )
    db.flush()

    from app.core.tenancy import tenant_scope

    with tenant_scope(str(tenant.id)):
        mcps = _register_mcps(db, str(tenant.id))
        try:
            _create_comms(db, str(tenant.id))
        except Exception:  # noqa: BLE001
            pass
        user = db.query(User).filter(User.email == data.email.lower()).first()
        miniyo = False
        if user:
            try:
                _create_miniyo(db, str(tenant.id), user)
                miniyo = True
            except Exception:  # noqa: BLE001 — Mini-yo es conveniencia, no bloquea
                pass
    db.commit()
    return {"ok": True, "empresa": slug, "mcps_registrados": mcps, "mini_yo": miniyo,
            "mensaje": "Plataforma lista — inicia sesión"}


PROMPT_CWPKG = """Eres un arquitecto de agentes para CWP (Cognition Workers Platform).
Genera un paquete de organización .cwpkg: un ZIP con esta estructura exacta:

    paquete.json            → datos estructurados (ver esquema abajo)
    manifest.yaml           → opcional, informativo
    paquete/NN-carpeta/*.md → fichas narrativas con frontmatter

paquete.json:
{
  "organizacion": "Nombre de la empresa",
  "descripcion": "...",
  "agentes": [{
    "id": "DW-01",
    "nombre": "...",
    "icono": "emoji",
    "tipo": "own",
    "mision": "…",
    "reglas": ["…"],
    "skills": ["slug-skill", ...],
    "tools": [{"conector": "utils|mcp-email|mcp-odoo|mcp-devin", "acceso": "all|custom|read",
               "tools": ["email_enviar", ...]}],       # 'custom' → tools concretas
    "conocimiento": ["area-slug", ...],
    "departamento": "ventas|operaciones|…"
  }],
  "skills": [{"slug": "…", "nombre": "…", "descripcion": "…",
              "instrucciones": "…", "done_when": "…"}],
  "conocimiento": [{"slug": "…", "nombre": "…", "contenido_md": "…"}]
}

Fichas paquete/NN-carpeta/*.md — frontmatter YAML + cuerpo markdown:
    ---
    id: DW-01
    tipo: agente          # agente | skill | conocimiento
    ---
    # Nombre
    Contenido narrativo de la ficha.

Reglas del paquete:
- tools con clase «lectura» → read, «interna»/«escritura» → write,
  «externa» → external. Las write/external se conceden tool a tool.
- Los conectores disponibles son los del docker: utils (docs/ficheros/DB),
  mcp-email, mcp-odoo, mcp-devin.
- El .cwpkg se carga desde Agentes → Cargar paquete.
"""


@router.get("/prompt-cwpkg", response_class=PlainTextResponse)
def prompt_cwpkg():
    return PlainTextResponse(
        PROMPT_CWPKG,
        headers={"Content-Disposition": 'attachment; filename="cwpkg-prompt.txt"'})
