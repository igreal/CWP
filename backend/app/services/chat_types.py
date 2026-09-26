"""Tipos compartidos del motor de chat (inbox / agentes)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ChatTurnResult:
    content_html: str
    trace: list[str] = field(default_factory=list)
    content_blocks: list[dict[str, Any]] = field(default_factory=list)
    out_scope: bool = False
    asset_ctx: str | None = None
    search_ctx: dict[str, str] | None = None
    clear_asset_ctx: bool = False
    audit_action: str = "respondió consulta"
    audit_detail: str = ""
    audit_result: str = "OK"


def trace_html(trace: list[str], out_scope: bool) -> str:
    if trace:
        pills = "".join(f'<span class="tool">{t}</span>' for t in trace)
        return f'<div class="chat-mcp-trace">{pills}</div>'
    if out_scope:
        return (
            '<div class="chat-mcp-trace">'
            '<span class="pill p-amber">Fuera de ámbito · sin lectura MCP</span>'
            "</div>"
        )
    return ""
