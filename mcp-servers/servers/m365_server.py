#!/usr/bin/env python3
"""MCP Microsoft 365 (CWP Spider) · correo y ficheros vía Graph para los digital workers.

Gobierno recomendado en CWP:
  read      m365_correo_buscar, m365_correo_leer, m365_adjuntos, m365_fichero_buscar
  external  m365_correo_borrador
El token de Graph lo inyecta CWP en ``cwp_ctx`` (permisos de aplicación de la empresa). Sin
contexto, el servidor usa M365_TENANT_ID / M365_CLIENT_ID / M365_CLIENT_SECRET del entorno.
Los agentes no envían correo: como mucho dejan un borrador para que lo revise una persona.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
from mcp.server.fastmcp import FastMCP

from shared.tenant_ctx import section, tenant_tool

mcp = FastMCP("Microsoft 365", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_M365_PORT", "8114")))
GRAPH = "https://graph.microsoft.com/v1.0"
MAX_BODY = int(os.getenv("M365_MAX_CUERPO", "12000"))
_env_token: dict[str, Any] = {}


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _token() -> Optional[str]:
    ctx = section("m365")
    if ctx and ctx.get("token"):
        return ctx["token"]
    tid, cid, sec = os.getenv("M365_TENANT_ID"), os.getenv("M365_CLIENT_ID"), os.getenv("M365_CLIENT_SECRET")
    if not (tid and cid and sec):
        return None
    if _env_token.get("exp", 0) > time.time() + 60:
        return _env_token["tok"]
    r = httpx.post(f"https://login.microsoftonline.com/{tid}/oauth2/v2.0/token", data={
        "client_id": cid, "client_secret": sec, "scope": "https://graph.microsoft.com/.default",
        "grant_type": "client_credentials"}, timeout=30)
    r.raise_for_status()
    d = r.json()
    _env_token.update(tok=d["access_token"], exp=time.time() + int(d.get("expires_in", 3600)))
    return _env_token["tok"]


def _allowed(mailbox: str) -> bool:
    ctx = section("m365") or {}
    allowed = [m.lower() for m in ctx.get("buzones") or []]
    return not allowed or mailbox.lower() in allowed


def _get(path: str, params: Optional[dict] = None) -> dict[str, Any]:
    tok = _token()
    if not tok:
        raise RuntimeError("Microsoft 365 no está conectado en Kiril (Descubrimiento → Integraciones)")
    r = httpx.get(GRAPH + path, params=params, headers={"Authorization": f"Bearer {tok}",
                                                        "Prefer": 'outlook.body-content-type="text"'}, timeout=30)
    if r.status_code >= 400:
        raise RuntimeError(f"Graph respondió {r.status_code}: {r.text[:200]}")
    return r.json()


def _addr(o: Optional[dict]) -> str:
    return ((o or {}).get("emailAddress") or {}).get("address", "")


@mcp.tool()
@tenant_tool
def m365_correo_buscar(buzon: str, consulta: str = "", carpeta: str = "inbox", max_resultados: int = 20) -> str:
    """Busca correos en un buzón permitido. consulta = texto libre de Graph ($search). Devuelve id, asunto,
    remitente, fecha y si tiene adjuntos (sin cuerpo)."""
    if not _allowed(buzon):
        return _json({"ok": False, "error": f"Buzón no permitido para agentes: {buzon}"})
    params: dict[str, Any] = {"$select": "id,subject,from,receivedDateTime,hasAttachments,conversationId",
                              "$top": str(max(1, min(50, max_resultados)))}
    if consulta:
        params["$search"] = f'"{consulta}"'
    else:
        params["$orderby"] = "receivedDateTime desc"
    try:
        data = _get(f"/users/{buzon}/mailFolders/{carpeta}/messages", params)
    except RuntimeError as exc:
        return _json({"ok": False, "error": str(exc)})
    return _json({"ok": True, "correos": [{"id": m["id"], "asunto": m.get("subject"), "de": _addr(m.get("from")),
                                           "fecha": m.get("receivedDateTime"), "adjuntos": m.get("hasAttachments"),
                                           "hilo": m.get("conversationId")} for m in data.get("value", [])]})


@mcp.tool()
@tenant_tool
def m365_correo_leer(buzon: str, correo_id: str) -> str:
    """Lee un correo: asunto, remitente, destinatarios, fecha y cuerpo en texto (recortado)."""
    if not _allowed(buzon):
        return _json({"ok": False, "error": f"Buzón no permitido para agentes: {buzon}"})
    try:
        m = _get(f"/users/{buzon}/messages/{correo_id}",
                 {"$select": "subject,from,toRecipients,ccRecipients,receivedDateTime,body,hasAttachments"})
    except RuntimeError as exc:
        return _json({"ok": False, "error": str(exc)})
    body = ((m.get("body") or {}).get("content") or "")
    body = re.sub(r"\n{3,}", "\n\n", body)[:MAX_BODY]
    return _json({"ok": True, "asunto": m.get("subject"), "de": _addr(m.get("from")),
                  "para": [_addr(x) for x in m.get("toRecipients") or []],
                  "cc": [_addr(x) for x in m.get("ccRecipients") or []], "fecha": m.get("receivedDateTime"),
                  "adjuntos": m.get("hasAttachments"), "cuerpo": body})


@mcp.tool()
@tenant_tool
def m365_adjuntos(buzon: str, correo_id: str) -> str:
    """Lista los adjuntos de un correo (nombre, tipo, tamaño). No descarga el contenido."""
    if not _allowed(buzon):
        return _json({"ok": False, "error": f"Buzón no permitido para agentes: {buzon}"})
    try:
        data = _get(f"/users/{buzon}/messages/{correo_id}/attachments", {"$select": "id,name,contentType,size"})
    except RuntimeError as exc:
        return _json({"ok": False, "error": str(exc)})
    return _json({"ok": True, "adjuntos": [{"id": a["id"], "nombre": a.get("name"), "tipo": a.get("contentType"),
                                            "bytes": a.get("size")} for a in data.get("value", [])]})


@mcp.tool()
@tenant_tool
def m365_fichero_buscar(sitio: str, consulta: str, max_resultados: int = 20) -> str:
    """Busca ficheros en un sitio de SharePoint (id o «host:/sites/nombre») por nombre o contenido indexado."""
    try:
        site = sitio
        if ":/sites/" in sitio:
            site = _get(f"/sites/{sitio}", {"$select": "id"})["id"]
        data = _get(f"/sites/{site}/drive/root/search(q='{consulta.replace(chr(39), '')}')",
                    {"$select": "id,name,webUrl,lastModifiedDateTime,size", "$top": str(min(50, max_resultados))})
    except (RuntimeError, KeyError) as exc:
        return _json({"ok": False, "error": str(exc)})
    return _json({"ok": True, "ficheros": [{"id": f["id"], "nombre": f.get("name"), "url": f.get("webUrl"),
                                            "modificado": f.get("lastModifiedDateTime"), "bytes": f.get("size")}
                                           for f in data.get("value", [])]})


@mcp.tool()
@tenant_tool
def m365_correo_borrador(buzon: str, para: str, asunto: str, cuerpo: str, responder_a: str = "") -> str:
    """Deja un BORRADOR en el buzón (no lo envía). Efecto externo: requiere aprobación en CWP."""
    if not _allowed(buzon):
        return _json({"ok": False, "error": f"Buzón no permitido para agentes: {buzon}"})
    tok = _token()
    if not tok:
        return _json({"ok": False, "error": "Microsoft 365 no está conectado en Kiril"})
    headers = {"Authorization": f"Bearer {tok}"}
    if responder_a:
        r = httpx.post(f"{GRAPH}/users/{buzon}/messages/{responder_a}/createReply", headers=headers,
                       json={"comment": cuerpo}, timeout=30)
    else:
        r = httpx.post(f"{GRAPH}/users/{buzon}/messages", headers=headers, timeout=30, json={
            "subject": asunto, "body": {"contentType": "Text", "content": cuerpo},
            "toRecipients": [{"emailAddress": {"address": a.strip()}} for a in para.split(",") if a.strip()]})
    if r.status_code >= 400:
        return _json({"ok": False, "error": f"Graph respondió {r.status_code}: {r.text[:200]}"})
    return _json({"ok": True, "borrador": r.json().get("id"), "nota": "Borrador creado; una persona lo revisa y lo envía"})


if __name__ == "__main__":
    mcp.run(transport="sse")
