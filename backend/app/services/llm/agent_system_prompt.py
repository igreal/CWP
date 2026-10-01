"""System prompt genérico a partir del agente configurado en BD (misión, reglas, skills).

El conocimiento ya NO se inyecta en el prompt: el agente recibe un índice de
áreas y navega la base de conocimiento (Blob) bajo demanda con las tools de
conocimiento. Así el prompt no crece con el catálogo y el contenido recuperado
entra como resultado de tool (datos), no como instrucción de sistema.
"""
from __future__ import annotations

from typing import Any

from app.core.config import settings
from app.models.agent import Agent
from app.models.skill import Skill


def _org_name() -> str:
    from app.services.tenant_service import current_org_name

    return current_org_name()
from app.services.skill_done_when import format_done_when_lines


def _format_reglas(reglas: list[Any]) -> str:
    if not reglas:
        return "- Responde siempre en español."
    lines: list[str] = []
    for item in reglas:
        if isinstance(item, str):
            lines.append(f"- {item}")
        elif isinstance(item, dict):
            label = item.get("label") or item.get("name") or "Regla"
            detail = item.get("detail") or item.get("text") or ""
            lines.append(f"- {label}: {detail}" if detail else f"- {label}")
    return "\n".join(lines) if lines else "- Responde siempre en español."


def _format_list(items: list[Any]) -> str:
    if not items:
        return ""
    return "\n".join(f"  - {item}" for item in items)


def _format_skill(skill: Skill) -> str:
    area = getattr(skill, "area", None)
    area_label = (area.path or "").rstrip("/") if area is not None else ""
    title = f"### {skill.name} ({area_label})" if area_label else f"### {skill.name}"
    parts = [title, skill.summary or skill.description or ""]
    if skill.description and skill.summary:
        parts.append(skill.description)
    if skill.flujo:
        parts.append("Flujo:\n" + _format_list(skill.flujo))
    if skill.reglas:
        parts.append("Reglas:\n" + _format_reglas(skill.reglas))
    done_lines = format_done_when_lines(getattr(skill, "done_when", None))
    if done_lines:
        parts.append(
            "Cierre de esta fase (el motor lo verifica):\n"
            + "\n".join(f"  - {line}" for line in done_lines)
        )
    if skill.guardrails:
        parts.append("Guardarraíles:\n" + _format_list(skill.guardrails))
    return "\n".join(p for p in parts if p)


from app.services.search_context_helpers import format_search_ctx_for_prompt


def build_agent_system_prompt(
    agent: Agent,
    session_ctx: str | None,
    search_ctx: dict[str, str] | None = None,
    restricted_tools: set[str] | None = None,
    knowledge_access: Any = None,
    session_files: list[Any] | None = None,
    max_tools_per_round: int | None = None,
) -> str:
    try:
        limit = int(max_tools_per_round) if max_tools_per_round else 8
    except (TypeError, ValueError):
        limit = 8
    if limit < 1:
        limit = 8

    reglas_txt = _format_reglas(agent.reglas or [])
    ctx = (
        f"Elemento en contexto: {session_ctx}"
        if session_ctx
        else "Aún no hay ningún elemento en contexto en esta sesión."
    )
    search_txt = format_search_ctx_for_prompt(search_ctx)
    mission = agent.mission or "Asistir al usuario dentro de tu ámbito configurado."

    skills_block = ""
    from app.services.platform_catalog_service import filter_runtime_skills

    runtime_skills = filter_runtime_skills(agent.skills)
    if runtime_skills:
        skills_block = "Capacidades (skills):\n\n" + "\n\n".join(_format_skill(s) for s in runtime_skills)

    if knowledge_access is None:
        from app.services.knowledge_access import resolve_agent_knowledge_access

        knowledge_access = resolve_agent_knowledge_access(agent)

    from app.services.knowledge_tools import knowledge_prompt_section

    knowledge_block = knowledge_prompt_section(knowledge_access)

    sections = [
        f"Eres el agente «{agent.name}» de {_org_name()}.",
        f"Misión:\n{mission}",
        f"Reglas operativas:\n{reglas_txt}",
        "- Usa las funciones disponibles (tools) para obtener datos reales cuando existan. No inventes cifras ni hechos.",
        "- Si una tool devuelve error o vacío, dilo sin inventar alternativas.",
        "- Responde en español, tono profesional y conciso. Solo lo que se pregunta.",
        "- Formato: Markdown acotado (negrita, cursiva, listas, tablas de máximo 4 columnas, código inline). Prohibido HTML crudo, imágenes y enlaces externos.",
        "- Si citas la fuente de un dato, una vez por sección al cierre, en cursiva (*Fuente: nombre_de_la_tool*). No repitas la misma tool en cada línea. Si una línea concreta viene de otra tool distinta a la de su sección, cítala aparte. La traza de chips bajo la respuesta ya lista las tools del turno.",
        "- Toda comparativa numérica (valor actual vs periodo anterior vs variación) va en tabla, no en lista de bullets. Máximo 4 columnas.",
        "- Las listas de bullets se reservan para lo cualitativo: lecturas, riesgos y siguientes acciones.",
        (
            f"- En un mismo turno llama como máximo a {limit} tools en paralelo, las más relevantes. "
            "Si necesitas más datos, espera el resultado y pide otra ronda. No dispares el catálogo entero."
        ),
    ]
    if restricted_tools:
        sections.append(
            "- Algunas fuentes de datos no están disponibles para este usuario por restricciones de acceso. "
            "Si te piden información fuera de tu alcance, indícalo en prosa de forma clara y no inventes datos."
        )
    sections.append(f"Contexto de sesión:\n{ctx}\n{search_txt}")
    if session_files:
        lines = [
            "Ficheros de esta conversación (usa file_id en las tools de fichero; "
            "no pidas ni inventes content_base64):"
        ]
        for item in session_files:
            name = getattr(item, "filename", None) or (item.get("nombre") if isinstance(item, dict) else None)
            fid = getattr(item, "id", None) or (item.get("file_id") if isinstance(item, dict) else None)
            size = getattr(item, "size_bytes", None)
            if isinstance(item, dict) and size is None:
                size = item.get("size_bytes")
            if name and fid:
                extra = f" · {size} bytes" if size is not None else ""
                lines.append(f"- {name} · file_id={fid}{extra}")
        if len(lines) > 1:
            sections.append("\n".join(lines))
    if skills_block:
        sections.append(skills_block)
    if knowledge_block:
        sections.append(knowledge_block)

    return "\n\n".join(sections) + "\n"
