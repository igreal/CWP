"""Textos y utilidades de chat derivados del agente configurado (sin hardcodear slug/nombre)."""
from __future__ import annotations

import html

from app.models.agent import Agent


def agent_display_name(agent: Agent) -> str:
    """Nombre corto para saludo (p. ej. 'Mario' desde 'Mario - Consulta de Activos')."""
    name = (agent.name or "Agente").strip()
    if " - " in name:
        return name.split(" - ", 1)[0].strip()
    if " · " in name:
        return name.split(" · ", 1)[0].strip()
    return name


def build_welcome_html(agent: Agent) -> str:
    short = html.escape(agent_display_name(agent))
    extra = agent.trigger_config if isinstance(agent.trigger_config, dict) else {}
    welcome = str(extra.get("welcome") or "").strip()
    if welcome:
        return f"Hola 👋 Soy <b>{short}</b>. {welcome}"
    mission = (agent.mission or "").strip()
    if mission:
        snippet = html.escape(mission[:280] + ("…" if len(mission) > 280 else ""))
        return f"Hola 👋 Soy <b>{short}</b>. {snippet}"
    return f"Hola 👋 Soy <b>{short}</b>. ¿En qué puedo ayudarte?"


def build_suggestions(agent: Agent) -> list[str]:
    extra = agent.trigger_config if isinstance(agent.trigger_config, dict) else {}
    custom = extra.get("suggestions")
    if isinstance(custom, list) and custom:
        return [str(s) for s in custom[:6]]
    return []


def audit_start_label(agent: Agent) -> str:
    return f"inició consulta → {agent.name or 'Agente'}"
