"""Catálogo operativo de conectores MCP — CRUD, discovery y estado."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session, joinedload

from app.models.agent import AgentMcpGrant
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.schemas.platform import McpServerOut, McpToolOut
from app.services.mcp_client import ping_server

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def slugify(value: str, *, max_len: int = 80) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower().strip())
    slug = slug.strip("-")
    return slug[:max_len] or "mcp"


def _tool_slug(name: str) -> str:
    base = slugify(name, max_len=76)
    return base or "tool"


def _synced_label(prefix: str = "sincronizado") -> str:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"{prefix} · {ts}"


def mcp_server_to_out(server: McpServer) -> McpServerOut:
    return McpServerOut(
        slug=server.slug,
        name=server.name,
        domain=server.domain,
        accent=server.accent,
        host=server.host,
        port=server.port,
        path=server.path,
        tls=server.tls,
        status=server.status,
        enabled=server.status == "activo",
        last_sync=server.last_sync,
        simulated=server.simulated,
        tools=[
            McpToolOut(
                id=t.id,
                slug=t.slug,
                name=t.name,
                description=t.description,
                governance=t.governance,
            )
            for t in server.tools
        ],
    )


def get_mcp_server(db: Session, slug: str) -> McpServer | None:
    return (
        db.query(McpServer)
        .options(joinedload(McpServer.tools))
        .filter(McpServer.slug == slug)
        .first()
    )


def list_mcp_servers_out(db: Session) -> list[McpServerOut]:
    servers = db.query(McpServer).options(joinedload(McpServer.tools)).order_by(McpServer.name).all()
    return [mcp_server_to_out(s) for s in servers]


def create_mcp_server(db: Session, data: dict[str, Any]) -> McpServer:
    slug = data["slug"].strip().lower()
    if not _SLUG_RE.match(slug):
        raise ValueError("El slug solo puede contener minúsculas, números y guiones")
    if db.query(McpServer).filter(McpServer.slug == slug).first():
        raise ValueError("Ya existe un conector con ese slug")

    server = McpServer(
        slug=slug,
        name=data["name"].strip(),
        domain=data.get("domain"),
        accent=data.get("accent"),
        host=data.get("host"),
        port=data.get("port"),
        path=data.get("path") or "/sse",
        tls=bool(data.get("tls", False)),
        status="activo" if data.get("enabled", True) else "inactivo",
        simulated=bool(data.get("simulated", False)),
        last_sync=None,
    )
    db.add(server)
    db.commit()
    db.refresh(server)
    return server


def update_mcp_server(db: Session, server: McpServer, data: dict[str, Any]) -> McpServer:
    if "name" in data and data["name"] is not None:
        server.name = data["name"].strip()
    if "domain" in data:
        server.domain = data["domain"]
    if "accent" in data:
        server.accent = data["accent"]
    if "host" in data:
        server.host = data["host"]
    if "port" in data:
        server.port = data["port"]
    if "path" in data and data["path"] is not None:
        server.path = data["path"]
    if "tls" in data and data["tls"] is not None:
        server.tls = bool(data["tls"])
    if "simulated" in data and data["simulated"] is not None:
        server.simulated = bool(data["simulated"])
    if "enabled" in data and data["enabled"] is not None:
        server.status = "activo" if data["enabled"] else "inactivo"

    server.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(server)
    return server


def set_mcp_server_enabled(db: Session, server: McpServer, enabled: bool) -> McpServer:
    server.status = "activo" if enabled else "inactivo"
    server.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(server)
    return server


def delete_mcp_server(db: Session, server: McpServer) -> None:
    grants = db.query(AgentMcpGrant).filter(AgentMcpGrant.mcp_server_id == server.id).count()
    if grants:
        raise ValueError("El conector tiene agentes vinculados. Revoca los grants antes de eliminarlo.")
    db.delete(server)
    db.commit()


def _apply_discovered_tools(db: Session, server: McpServer, tool_details: list[dict[str, Any]]) -> dict[str, int]:
    remote_names = {t["name"] for t in tool_details if t.get("name")}
    existing = {t.name: t for t in server.tools}
    added = updated = removed = 0

    for detail in tool_details:
        name = detail.get("name")
        if not name:
            continue
        desc = detail.get("description")
        tool = existing.get(name)
        if not tool:
            tool = next((t for t in server.tools if t.slug == _tool_slug(name)), None)
        if not tool:
            # Fail-closed: una tool recién descubierta queda SIN clasificar:
            # no se ofrece ni se ejecuta. El default benigno "read" era el
            # agujero (jira, sftp, fs… nacían como lectura y se ejecutaban).
            tool = McpTool(server_id=server.id, slug=_tool_slug(name), name=name, governance="")
            db.add(tool)
            added += 1
        else:
            updated += 1
        tool.name = name
        tool.description = desc
        schema = detail.get("input_schema") or detail.get("inputSchema")
        if isinstance(schema, dict):
            tool.input_schema = schema
        tool.ui_resource_uri = detail.get("ui_resource_uri") or None

    to_remove = [t for t in list(server.tools) if t.name not in remote_names]
    for tool in to_remove:
        db.delete(tool)
        removed += 1

    return {"added": added, "updated": updated, "removed": removed}


def discover_mcp_tools(db: Session, server: McpServer) -> dict[str, Any]:
    try:
        result = ping_server(server)
    except Exception as exc:
        return {"ok": False, "server": server.slug, "error": str(exc)}

    if not result.get("ok"):
        return result

    tool_details = result.get("tool_details") or [{"name": n} for n in result.get("tools", [])]
    counts = _apply_discovered_tools(db, server, tool_details)
    server.simulated = False
    server.last_sync = _synced_label("tools descubiertas")
    server.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(server)

    return {
        "ok": True,
        "server": server.slug,
        "url": result.get("url"),
        "tools": [t["name"] for t in tool_details],
        "counts": counts,
        "server_out": mcp_server_to_out(server),
    }


def _normalize_governance_value(governance: str) -> str:
    from app.core.mcp_governance import GOVERNANCE_VALUES

    raw = (governance or "").strip().lower()
    if raw not in GOVERNANCE_VALUES:
        raise ValueError(
            "Gobierno no válido. Usa vacío (sin clasificar), read, write, external o legacy."
        )
    return raw


def _find_server_tool(server: McpServer, tool_slug: str) -> McpTool:
    tool = next((t for t in (server.tools or []) if t.slug == tool_slug or t.name == tool_slug), None)
    if tool is None:
        raise KeyError(tool_slug)
    return tool


def _tool_out(tool: McpTool) -> McpToolOut:
    return McpToolOut(
        id=tool.id,
        slug=tool.slug,
        name=tool.name,
        description=tool.description,
        governance=tool.governance,
    )


def set_mcp_tool_governance(db: Session, server: McpServer, tool_slug: str, governance: str) -> McpTool:
    raw = _normalize_governance_value(governance)
    tool = _find_server_tool(server, tool_slug)
    tool.governance = raw
    server.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(tool)
    return tool


def set_mcp_tools_governance(
    db: Session,
    server: McpServer,
    items: list[tuple[str, str]],
) -> list[McpTool]:
    if not items:
        raise ValueError("Indica al menos una tool para clasificar.")
    if len(items) > 300:
        raise ValueError("Como máximo 300 tools por lote.")

    normalized: list[tuple[McpTool, str]] = []
    seen: set[str] = set()
    for slug, governance in items:
        key = (slug or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        normalized.append((_find_server_tool(server, key), _normalize_governance_value(governance)))

    if not normalized:
        raise ValueError("Indica al menos una tool para clasificar.")

    now = datetime.utcnow()
    updated: list[McpTool] = []
    for tool, raw in normalized:
        tool.governance = raw
        updated.append(tool)
    server.updated_at = now
    db.commit()
    for tool in updated:
        db.refresh(tool)
    return updated


def ping_mcp_server(db: Session, server: McpServer) -> dict[str, Any]:
    return ping_server(server)


def is_server_operational(server: McpServer) -> bool:
    return server.status == "activo" and not server.simulated
