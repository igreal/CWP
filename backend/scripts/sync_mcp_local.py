#!/usr/bin/env python3
"""Registra/actualiza en Kiril los MCP de Docker local (host único, puertos 8101-8106).

No usar en Azure/PRO: allí cada MCP es una Container App con FQDN propio en :443.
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
from app.services.published_examples import EXAMPLE_CODE_FORMAT

LOCAL_MCP = [
    {
        "slug": "activos",
        "name": "Activos",
        "domain": "Ficha del inmueble (NewMMT · ALS_NEWMMT)",
        "accent": "teal",
        "port": 8101,
        "path": "/sse",
        "tools": [
            {"slug": "resolve", "name": "resolve_asset_id", "desc": "Resuelve activo por ID Prinex, fragmento o referencia catastral.", "governance": "read"},
            {
                "slug": "get_ficha",
                "name": "get_ficha_activo",
                "desc": "Ficha general del inmueble: dirección postal, CP, tipología, superficie. Usar para «dónde está».",
                "governance": "read",
            },
            {
                "slug": "get_general",
                "name": "get_asset_general",
                "desc": "Datos generales estructurados (NewMMT/GDP): dirección, tipología, superficie. Preferida para ubicación.",
                "governance": "read",
            },
            {"slug": "search", "name": "search_activos", "desc": "Busca activos por fragmento de ID, prefijo AP/VI, provincia, CP, localidad, calle y modo acabe/contenga.", "governance": "read"},
            {
                "slug": "dossier",
                "name": "get_asset_full_dossier",
                "desc": "Ficha completa orquestada (todas las fuentes). Usar para resumen o «dime todo».",
                "governance": "read",
            },
        ],
    },
    {
        "slug": "prinex",
        "name": "Prinex",
        "domain": "Datos de cartera (ANT_ANPRPROPDB + ALSPX)",
        "accent": "blue",
        "port": 8102,
        "path": "/sse",
        "tools": [
            {"slug": "get_cartera", "name": "get_cartera_activo", "desc": "Datos del activo en cartera.", "governance": "read"},
            {"slug": "list_estados", "name": "list_estados_activo", "desc": "Estados operativos del activo.", "governance": "read"},
            {"slug": "get_tenant", "name": "get_tenant_contract", "desc": "Contrato alquiler / ex-tenant.", "governance": "read"},
        ],
    },
    {
        "slug": "judicial",
        "name": "Judicial / SAE",
        "domain": "Expedientes judiciales (alssae-SAE_ALISEDA)",
        "accent": "violet",
        "port": 8103,
        "path": "/sse",
        "tools": [
            {"slug": "list_exp", "name": "list_expedientes_sae", "desc": "Expedientes: tipo, fase, juzgado.", "governance": "read"},
            {"slug": "get_exp", "name": "get_expediente_sae", "desc": "Detalle: procedimiento, procurador, estado.", "governance": "read"},
        ],
    },
    {
        "slug": "ocupacion",
        "name": "Ocupación / GDP",
        "domain": "Posesión y ocupación (ALS_GDP)",
        "accent": "amber",
        "port": 8104,
        "path": "/sse",
        "tools": [
            {"slug": "get_poss", "name": "get_possession_status", "desc": "Estado posesorio completo GDP: ocupación, servicios, negociación, habitabilidad.", "governance": "read"},
            {"slug": "get_inf", "name": "get_occupancy_reports", "desc": "Informes ocupacionales: observaciones, fechas e informador.", "governance": "read"},
            {
                "slug": "get_reg",
                "name": "get_asset_registro_catastro",
                "desc": "Solo catastro y registro (referencia catastral, finca). NO incluye dirección postal.",
                "governance": "read",
            },
            {"slug": "get_pos", "name": "get_posesion", "desc": "Ocupación básica (retrocompat). Preferir get_possession_status.", "governance": "legacy"},
            {"slug": "list_inf", "name": "list_informes_ocupacionales", "desc": "Informes ocupacionales (retrocompat). Preferir get_occupancy_reports.", "governance": "legacy"},
            {"slug": "list_occ", "name": "list_ocupantes", "desc": "Recuento de ocupantes y menores.", "governance": "read"},
        ],
    },
    {
        "slug": "utils",
        "name": "Utils",
        "domain": "Excel y filesystem (transversal). JIRA/SFTP/correo: pendiente.",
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
                "desc": "Escribe un .xlsx. Tablas grandes: hojas_ref (paso:N del ciclo). Tablas pequeñas: hojas_json. Kiril registra el fichero; el modelo no transporta filas.",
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
                "desc": "Deposita un fichero del ciclo en deposito/. Efecto externo: PRINEX puede recogerlo.",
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
        "slug": "sareb",
        "name": "SAREB / DE-VAYS",
        "domain": "Bucket VAyS y ficha qprnx (ALSPM_OTHERS)",
        "accent": "orange",
        "port": 8106,
        "path": "/sse",
        "tools": [
            {
                "slug": "query_bucket_vays",
                "name": "query_bucket_vays",
                "desc": "Bucket VAyS: lista de IDs SAREB del perímetro (entero de 4 a 8 dígitos) → ID PRINEX, inmueble, reserva, DS_VAYS, promoción. Query fija. No hay IDs fijos.",
                "governance": "read",
            },
            {
                "slug": "datos_basicos_inmueble",
                "name": "datos_basicos_inmueble",
                "desc": (
                    "Ficha básica PRINEX (qprnx) por CODIGO_INMUEBLE_COMPLETO "
                    f"(formato {EXAMPLE_CODE_FORMAT}). Los códigos salen del bucket; "
                    "no hay códigos fijos. Pestaña PS."
                ),
                "governance": "read",
            },
        ],
    },
]


def main() -> None:
    if settings.ENVIRONMENT == "production":
        print(
            "sync_mcp_local.py omitido: en Azure cada MCP tiene FQDN propio en :443. "
            "No se toca el catálogo (host.docker.internal:8101-8106 pisaría los registros de PRO).",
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
            server.host = host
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
        print(f"MCP locales registrados en Kiril (host={host}, MCP_LIVE_ENABLED={settings.MCP_LIVE_ENABLED})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
