#!/usr/bin/env python3
"""Registra/actualiza en CWP los MCP de Docker local (mcp-servers/, host único).

Hoy: utils (Excel + ficheros, puerto 8105). Cada servidor nuevo se añade a LOCAL_MCP.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.system_role_mcp_grants import ensure_system_role_mcp_grants
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool

LOCAL_MCP = [
    {
        "slug": "utils",
        "name": "Utils",
        "domain": "Excel y ficheros en sandbox (transversal)",
        "accent": "slate",
        "port": 8105,
        "path": "/sse",
        "tools": [
            {
                "slug": "excel_metadatos",
                "name": "excel_metadatos",
                "desc": "Forma del libro: hojas, ultima_fila, ultima_columna y dimensión. No lee celdas. Usar antes de excel_rango.",
                "governance": "read",
            },
            {
                "slug": "excel_rango",
                "name": "excel_rango",
                "desc": "Celdas literales de un rango A1. Sin cabecera. hoja vacía = primera; hasta vacío = final de hoja. Celda vacía = null.",
                "governance": "read",
            },
            {
                "slug": "excel_validar",
                "name": "excel_validar",
                "desc": "Valida un Excel contra plantilla estructural o columnas requeridas.",
                "governance": "read",
            },
            {
                "slug": "excel_escribir",
                "name": "excel_escribir",
                "desc": "Escribe un .xlsx. Tablas grandes: hojas_ref (paso:N del ciclo). Tablas pequeñas: hojas_json. CWP registra el fichero; el modelo no transporta filas.",
                "governance": "write",
            },
            {
                "slug": "fs_listar",
                "name": "fs_listar",
                "desc": "Lista una carpeta del sandbox (inbox, work, deposito).",
                "governance": "read",
            },
            {
                "slug": "fs_depositar",
                "name": "fs_depositar",
                "desc": "Deposita un fichero del ciclo en deposito/. Efecto externo: otro sistema puede recogerlo.",
                "governance": "external",
            },
            {
                "slug": "fs_recoger",
                "name": "fs_recoger",
                "desc": "Recoge un fichero o ZIP del sandbox. Evidencia = sha256; el binario no se custodia.",
                "governance": "read",
            },
            {
                "slug": "fs_sanear_nombre",
                "name": "fs_sanear_nombre",
                "desc": "Normaliza un nombre de fichero. No escribe.",
                "governance": "read",
            },
            {
                "slug": "fs_renombrar",
                "name": "fs_renombrar",
                "desc": "Renombra en inbox/ o work/. El depósito no se toca por aquí.",
                "governance": "write",
            },
        ],
    },
    {
        "slug": "m365",
        "name": "Microsoft 365",
        "domain": "Correo y ficheros de Microsoft 365 (CWP Spider)",
        "accent": "blue",
        "host": "mcp-m365",
        "port": 8114,
        "path": "/sse",
        "tools": [
            {"slug": "m365_correo_buscar", "name": "m365_correo_buscar",
             "desc": "Busca correos en un buzón permitido (sin cuerpo).", "governance": "read"},
            {"slug": "m365_correo_leer", "name": "m365_correo_leer",
             "desc": "Lee un correo: cabeceras y cuerpo en texto.", "governance": "read"},
            {"slug": "m365_adjuntos", "name": "m365_adjuntos",
             "desc": "Lista los adjuntos de un correo sin descargarlos.", "governance": "read"},
            {"slug": "m365_fichero_buscar", "name": "m365_fichero_buscar",
             "desc": "Busca ficheros en un sitio de SharePoint.", "governance": "read"},
            {"slug": "m365_correo_borrador", "name": "m365_correo_borrador",
             "desc": "Deja un borrador de correo (no lo envía).", "governance": "external"},
        ],
    },
    {
        "slug": "jira",
        "name": "Jira",
        "domain": "Incidencias y flujos de trabajo (CWP Spider)",
        "accent": "indigo",
        "host": "mcp-jira",
        "port": 8115,
        "path": "/sse",
        "tools": [
            {"slug": "jira_buscar", "name": "jira_buscar", "desc": "Busca incidencias con JQL.", "governance": "read"},
            {"slug": "jira_incidencia", "name": "jira_incidencia", "desc": "Detalle de una incidencia.",
             "governance": "read"},
            {"slug": "jira_crear_issue", "name": "jira_crear_issue", "desc": "Crea una incidencia.",
             "governance": "external"},
            {"slug": "jira_comentar", "name": "jira_comentar", "desc": "Comenta una incidencia.",
             "governance": "external"},
            {"slug": "jira_transicionar", "name": "jira_transicionar", "desc": "Cambia el estado de una incidencia.",
             "governance": "external"},
        ],
    },
    {
        "slug": "imagenes",
        "name": "Imágenes",
        "domain": "Generación local de imagen con ComfyUI + FLUX (GPU del host, sin APIs externas)",
        "accent": "violet",
        "host": "mcp-imagenes",
        "port": 8128,
        "path": "/sse",
        "tools": [
            {"slug": "imagen_estado", "name": "imagen_estado",
             "desc": "Estado del motor local de imagen (ComfyUI, GPU, cola).", "governance": "read"},
            {"slug": "imagen_listar", "name": "imagen_listar",
             "desc": "Lista las imágenes generadas con su metadato.", "governance": "read"},
            {"slug": "imagen_generar", "name": "imagen_generar",
             "desc": "Genera una imagen con FLUX.1-schnell y la guarda en /data/imagenes.",
             "governance": "write"},
        ],
    },
]


def main() -> None:
    if settings.ENVIRONMENT == "production":
        print(
            "sync_mcp_local.py omitido en production: registra los MCP desde la consola.",
            file=sys.stderr,
        )
        return

    host = settings.MCP_DEFAULT_HOST or "host.docker.internal"
    synced_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    db = SessionLocal()
    try:
        for spec in LOCAL_MCP:
            server = db.query(McpServer).filter(McpServer.slug == spec["slug"]).first()
            if not server:
                server = McpServer(slug=spec["slug"])
                db.add(server)
            server.name = spec["name"]
            server.domain = spec["domain"]
            server.accent = spec["accent"]
            server.host = spec.get("host") or host
            server.port = spec["port"]
            server.path = spec["path"]
            server.tls = False
            server.status = "activo"
            server.simulated = False
            server.last_sync = f"sincronizado · {synced_at}"
            db.flush()

            existing_tools = {t.slug: t for t in server.tools}
            for t in spec["tools"]:
                tool = existing_tools.get(t["slug"])
                if not tool:
                    tool = McpTool(server_id=server.id, slug=t["slug"])
                    db.add(tool)
                tool.name = t["name"]
                tool.description = t["desc"]
                tool.governance = t.get("governance", "")
            stale = existing_tools.get("excel_leer")
            if stale:
                db.delete(stale)

        db.commit()
        ensure_system_role_mcp_grants(db)
        print(f"MCP locales registrados en CWP (host={host}, MCP_LIVE_ENABLED={settings.MCP_LIVE_ENABLED})")
    finally:
        db.close()


if __name__ == "__main__":
    from app.services.tenant_service import each_tenant_main

    each_tenant_main(main)
