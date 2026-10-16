#!/usr/bin/env python3
"""MCP Jira (CWP Spider) · consulta y registro de incidencias para los digital workers.

Gobierno recomendado en CWP:
  read      jira_buscar, jira_incidencia
  external  jira_crear_issue, jira_comentar, jira_transicionar
La URL y la cabecera de autenticación las inyecta CWP en ``cwp_ctx``; sin contexto se usan
JIRA_BASE_URL y JIRA_EMAIL + JIRA_API_TOKEN (Cloud) o JIRA_PAT (Data Center).
"""
from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
from mcp.server.fastmcp import FastMCP

from shared.tenant_ctx import section, tenant_tool

mcp = FastMCP("Jira", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_JIRA_PORT", "8115")))


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _conn() -> tuple[str, str, bool]:
    ctx = section("jira")
    if ctx and ctx.get("base_url") and ctx.get("auth"):
        return ctx["base_url"], ctx["auth"], bool(ctx.get("cloud", True))
    base = os.getenv("JIRA_BASE_URL", "").rstrip("/")
    if not base:
        raise RuntimeError("Jira no está conectado en Kiril (Descubrimiento → Integraciones)")
    if os.getenv("JIRA_PAT"):
        return base, f"Bearer {os.environ['JIRA_PAT']}", False
    raw = f"{os.getenv('JIRA_EMAIL', '')}:{os.getenv('JIRA_API_TOKEN', '')}".encode()
    return base, "Basic " + base64.b64encode(raw).decode(), True


def _call(method: str, path: str, *, params: Optional[dict] = None, body: Optional[dict] = None) -> Any:
    base, auth, cloud = _conn()
    api = "3" if cloud else "2"
    r = httpx.request(method, f"{base}/rest/api/{api}{path}", params=params, json=body, timeout=30,
                      headers={"Authorization": auth, "Accept": "application/json"})
    if r.status_code >= 400:
        raise RuntimeError(f"Jira respondió {r.status_code}: {r.text[:300]}")
    return r.json() if r.content else {}


def _adf(text: str) -> dict[str, Any]:
    return {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}]}


def _cloud() -> bool:
    try:
        return _conn()[2]
    except RuntimeError:
        return True


@mcp.tool()
@tenant_tool
def jira_buscar(jql: str, max_resultados: int = 20) -> str:
    """Busca incidencias con JQL. Devuelve clave, resumen, estado, asignado y fechas."""
    try:
        if _cloud():
            data = _call("GET", "/search/jql", params={"jql": jql, "maxResults": min(50, max_resultados),
                                                       "fields": "summary,status,assignee,created,updated"})
        else:
            data = _call("GET", "/search", params={"jql": jql, "maxResults": min(50, max_resultados),
                                                   "fields": "summary,status,assignee,created,updated"})
    except RuntimeError as exc:
        return _json({"ok": False, "error": str(exc)})
    return _json({"ok": True, "incidencias": [{
        "clave": i["key"], "resumen": i["fields"].get("summary"), "estado": (i["fields"].get("status") or {}).get("name"),
        "asignado": (i["fields"].get("assignee") or {}).get("displayName"), "creada": i["fields"].get("created"),
        "actualizada": i["fields"].get("updated")} for i in data.get("issues", [])]})


@mcp.tool()
@tenant_tool
def jira_incidencia(clave: str) -> str:
    """Detalle de una incidencia: resumen, estado, descripción, adjuntos y últimos comentarios."""
    try:
        i = _call("GET", f"/issue/{clave}", params={"fields": "summary,status,description,attachment,comment,labels"})
    except RuntimeError as exc:
        return _json({"ok": False, "error": str(exc)})
    f = i.get("fields") or {}
    desc = f.get("description")
    if isinstance(desc, dict):
        desc = " ".join(t.get("text", "") for p in desc.get("content", []) for t in p.get("content", []) if isinstance(t, dict))
    return _json({"ok": True, "clave": i.get("key"), "resumen": f.get("summary"),
                  "estado": (f.get("status") or {}).get("name"), "descripcion": (desc or "")[:6000],
                  "etiquetas": f.get("labels") or [],
                  "adjuntos": [{"nombre": a.get("filename"), "bytes": a.get("size")} for a in f.get("attachment") or []],
                  "comentarios": [{"autor": (c.get("author") or {}).get("displayName"), "fecha": c.get("created")}
                                  for c in ((f.get("comment") or {}).get("comments") or [])[-5:]]})


@mcp.tool()
@tenant_tool
def jira_crear_issue(proyecto: str, resumen: str, descripcion: str = "", tipo: str = "Task",
                     etiquetas: str = "") -> str:
    """Crea una incidencia. Efecto externo: CWP pide aprobación salvo que la persona responsable lo libere."""
    fields: dict[str, Any] = {"project": {"key": proyecto}, "summary": resumen[:250], "issuetype": {"name": tipo}}
    if descripcion:
        fields["description"] = _adf(descripcion) if _cloud() else descripcion
    if etiquetas:
        fields["labels"] = [e.strip() for e in etiquetas.split(",") if e.strip()]
    try:
        r = _call("POST", "/issue", body={"fields": fields})
    except RuntimeError as exc:
        return _json({"ok": False, "error": str(exc)})
    return _json({"ok": True, "clave": r.get("key")})


@mcp.tool()
@tenant_tool
def jira_comentar(clave: str, texto: str) -> str:
    """Añade un comentario a una incidencia (efecto externo)."""
    try:
        _call("POST", f"/issue/{clave}/comment", body={"body": _adf(texto) if _cloud() else texto})
    except RuntimeError as exc:
        return _json({"ok": False, "error": str(exc)})
    return _json({"ok": True})


@mcp.tool()
@tenant_tool
def jira_transicionar(clave: str, estado: str) -> str:
    """Mueve una incidencia al estado indicado si la transición existe (efecto externo)."""
    try:
        ts = _call("GET", f"/issue/{clave}/transitions").get("transitions", [])
        t = next((t for t in ts if (t.get("to") or {}).get("name", "").lower() == estado.lower()
                  or t.get("name", "").lower() == estado.lower()), None)
        if t is None:
            return _json({"ok": False, "error": f"No hay transición a «{estado}»",
                          "disponibles": [(x.get("to") or {}).get("name") for x in ts]})
        _call("POST", f"/issue/{clave}/transitions", body={"transition": {"id": t["id"]}})
    except RuntimeError as exc:
        return _json({"ok": False, "error": str(exc)})
    return _json({"ok": True, "estado": estado})


if __name__ == "__main__":
    mcp.run(transport="sse")
