"""Dump de configuración de un agente para revisión/cirugía (solo superadmin).

El TXT reúne la ficha del agente, las skills asociadas y el knowledge de las
áreas concedidas. No es un formato de importación: sirve para pegarlo en un
chat y pedir cambios concretos.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.services import agent_access_service as access_svc
from app.services import agent_catalog_service as agent_catalog
from app.services.knowledge_area_service import KNOWLEDGE_GRANT_NONE, agent_knowledge_grants_out
from app.services.knowledge_storage import (
    KnowledgeEntry,
    KnowledgeStorageError,
    folder_prefix,
    get_knowledge_storage,
)
from app.services.platform_catalog_service import skill_sort_key, skill_to_out

BUNDLE_VERSION = 1
TEXT_EXTENSIONS = (".md", ".txt", ".csv", ".json", ".yaml", ".yml")
MAX_KNOWLEDGE_FILES = 400
MAX_FILE_CHARS = 80_000
MAX_KNOWLEDGE_CHARS = 500_000

_SEP = "=" * 78
_SUB = "-" * 78


def bundle_download_filename(slug: str) -> str:
    safe = (slug or "agente").replace("/", "-").replace("\\", "-")
    return f"agente-{safe}-configuracion.txt"


def bundle_content_disposition(filename: str) -> str:
    ascii_name = filename.encode("ascii", "replace").decode("ascii").replace('"', "")
    return f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(filename)}'


def render_agent_bundle_txt(db: Session, agent: Agent) -> str:
    """Texto plano con la configuración completa del agente."""
    snapshot = agent_catalog.agent_to_out(
        agent, agent_catalog.list_all_mcp_servers(db), db=db
    )
    access = access_svc.access_to_out(db, access_svc.list_access(db, agent))
    skills = sorted(agent.skills or [], key=skill_sort_key)
    skill_payloads = [skill_to_out(skill, db) for skill in skills]
    knowledge_grants = _granted_knowledge(db, agent)
    try:
        storage = get_knowledge_storage()
    except KnowledgeStorageError:
        storage = None
    return format_agent_bundle(
        snapshot=snapshot,
        access=access,
        skill_payloads=skill_payloads,
        knowledge_grants=knowledge_grants,
        storage=storage,
    )


def format_agent_bundle(
    *,
    snapshot,
    access: list[dict[str, Any]],
    skill_payloads: list[dict[str, Any]],
    knowledge_grants: list[dict[str, str]],
    storage=None,
    generated: str | None = None,
) -> str:
    knowledge_sections, knowledge_index = collect_knowledge_sections(
        knowledge_grants, storage=storage
    )
    stamp = generated or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines: list[str] = [
        f"KIRIL_AGENT_BUNDLE v{BUNDLE_VERSION}",
        f"generado: {stamp}",
        f"agente: {snapshot.slug} · {snapshot.name}",
        "",
        "Uso: pega este fichero en el chat de Cursor y pide cambios quirúrgicos",
        "(misión, reglas, skills, done_when, knowledge). No es un formato de importación.",
        "",
        _SEP,
        "ÍNDICE",
        _SEP,
        f"- AGENTE {snapshot.slug}",
        f"- ACCESO ({len(access)} grant(s))",
        f"- MCP ({sum(1 for g in snapshot.mcp_grants if g.granted)} conector(es) concedido(s))",
        f"- SKILLS ({len(skill_payloads)})",
    ]
    for payload in skill_payloads:
        lines.append(f"  - {payload['slug']}  ({payload.get('status') or '—'})")
    if not skill_payloads:
        lines.append("  (ninguna)")
    lines.append(f"- KNOWLEDGE ({len(knowledge_grants)} área(s) concedida(s))")
    if knowledge_index:
        for item in knowledge_index:
            lines.append(f"  - {item}")
    else:
        lines.append("  (sin ficheros o sin áreas concedidas)")

    lines.extend(_render_agent_section(snapshot))
    lines.extend(_render_access_section(access))
    lines.extend(_render_mcp_section(snapshot.mcp_grants))
    lines.extend(_render_skills_section(skill_payloads))
    lines.extend(knowledge_sections)
    lines.append("")
    lines.append(_SEP)
    lines.append("FIN KIRIL_AGENT_BUNDLE")
    lines.append(_SEP)
    return "\n".join(lines) + "\n"


def _granted_knowledge(db: Session, agent: Agent) -> list[dict[str, str]]:
    from app.services.knowledge_area_service import list_areas

    areas = {area.slug: area for area in list_areas(db)}
    granted: list[dict[str, str]] = []
    for grant in agent_knowledge_grants_out(db, agent):
        level = grant.get("access_level") or ""
        if not level or level == KNOWLEDGE_GRANT_NONE:
            continue
        area = areas.get(grant["area_slug"])
        granted.append(
            {
                **grant,
                "path_prefix": area.path_prefix if area else f"{grant['area_slug']}/",
            }
        )
    return granted


def _render_agent_section(snapshot) -> list[str]:
    lines = [
        "",
        _SEP,
        "SECCIÓN: AGENTE",
        _SEP,
        f"slug: {snapshot.slug}",
        f"name: {snapshot.name}",
        f"icon: {snapshot.icon or ''}",
        f"type: {snapshot.type}",
        f"mode: {snapshot.mode}",
        f"status: {snapshot.status}",
        f"enabled: {snapshot.enabled}",
        f"owner: {snapshot.owner or ''}",
        f"owner_user_id: {snapshot.owner_user_id or ''}",
        f"alcance: {_csv(snapshot.alcance)}",
        f"routing_users: {_csv(snapshot.routing_users)}",
        f"llm_deployment: {getattr(snapshot, 'llm_deployment', None) or '(plataforma)'}",
        "",
        _SUB,
        "misión",
        _SUB,
        snapshot.mission or "(vacío)",
        "",
        _SUB,
        "reglas",
        _SUB,
        _bullets(snapshot.reglas),
        "",
        _SUB,
        "response_config",
        _SUB,
        _json(snapshot.response_config or {}),
        "",
        _SUB,
        "trigger_config",
        _SUB,
        _json(snapshot.trigger_config),
        "",
        _SUB,
        "checkpoint_config",
        _SUB,
        _json(snapshot.checkpoint_config),
        "",
        _SUB,
        "knowledge_grants",
        _SUB,
    ]
    grants = snapshot.knowledge_grants or []
    if not grants:
        lines.append("(ninguno)")
    else:
        for grant in grants:
            lines.append(
                f"- {grant.area_slug}  name={grant.area_name}  access={grant.access_level}"
            )
    return lines


def _render_access_section(access: list[dict[str, Any]]) -> list[str]:
    lines = ["", _SEP, "SECCIÓN: ACCESO", _SEP]
    if not access:
        lines.append("(sin grants; solo superadmin y admin de plataforma lo ven en bandeja)")
        return lines
    for row in access:
        lines.append(
            f"- {row.get('principal_type')}  {row.get('principal_label')}  "
            f"level={row.get('level')}  id={row.get('principal_id')}"
        )
    return lines


def _render_mcp_section(grants) -> list[str]:
    lines = ["", _SEP, "SECCIÓN: MCP", _SEP]
    granted = [g for g in grants if g.granted]
    if not granted:
        lines.append("(sin conectores concedidos)")
        return lines
    for grant in granted:
        lines.append(
            f"- {grant.mcp_slug}  name={grant.mcp_name}  "
            f"access={grant.access_level}  server_enabled={grant.server_enabled}"
        )
        tools = grant.tools or []
        if grant.access_level == "custom":
            tools = [t for t in tools if t.allowed]
        if not tools:
            lines.append("    (sin tools listadas)")
            continue
        for tool in tools:
            extra = f"  allowed={tool.allowed}" if grant.access_level == "custom" else ""
            desc = f"  — {tool.description}" if tool.description else ""
            lines.append(f"    · {tool.name}  governance={tool.governance}{extra}{desc}")
    return lines


def _render_skills_section(payloads: list[dict[str, Any]]) -> list[str]:
    lines = ["", _SEP, f"SECCIÓN: SKILLS ({len(payloads)})", _SEP]
    if not payloads:
        lines.append("(ninguna skill asociada)")
        return lines
    for index, payload in enumerate(payloads, start=1):
        lines.extend(
            [
                "",
                _SUB,
                f"SKILL {index}/{len(payloads)}  slug={payload.get('slug')}",
                _SUB,
                f"name: {payload.get('name')}",
                f"version: {payload.get('version')}",
                f"status: {payload.get('status')}",
                f"area_path: {payload.get('area_path') or ''}",
                f"area_name: {payload.get('area_name') or ''}",
                f"owner: {payload.get('owner') or ''}",
                "",
                "summary:",
                payload.get("summary") or "(vacío)",
                "",
                "description:",
                payload.get("description") or "(vacío)",
                "",
                "flujo:",
                _json(payload.get("flujo") or []),
                "",
                "reglas:",
                _json(payload.get("reglas") or []),
                "",
                "done_when:",
                _json(payload.get("done_when") or {}),
                "",
                "required_tools:",
                _json(payload.get("required_tools") or []),
                "",
                "guardrails:",
                _json(payload.get("guardrails") or []),
            ]
        )
        validation = payload.get("tool_validation") or {}
        orphan = validation.get("orphan") if isinstance(validation, dict) else None
        if orphan:
            lines.extend(["", f"tools huérfanas: {_csv(orphan)}"])
    return lines


def collect_knowledge_sections(
    grants: list[dict[str, str]],
    storage=None,
) -> tuple[list[str], list[str]]:
    lines = ["", _SEP, f"SECCIÓN: KNOWLEDGE ({len(grants)} área(s))", _SEP]
    index: list[str] = []
    if not grants:
        lines.append("(sin áreas concedidas)")
        return lines, index

    if storage is None:
        lines.append("(no se pudo abrir el almacén de conocimiento)")
        return lines, index

    knowledge_chars = 0
    files_seen = 0
    truncated_total = False

    for grant in grants:
        slug = grant["area_slug"]
        prefix = grant.get("path_prefix") or f"{slug}/"
        lines.extend(
            [
                "",
                _SUB,
                f"ÁREA {slug}  name={grant.get('area_name')}  access={grant.get('access_level')}  "
                f"prefix={prefix}",
                _SUB,
            ]
        )
        try:
            files = _walk_knowledge_files(storage, prefix)
        except KnowledgeStorageError as exc:
            lines.append(f"(no se pudo listar {prefix}: {exc})")
            continue

        if not files:
            lines.append("(carpeta vacía o inexistente)")
            continue

        remaining_slots = max(0, MAX_KNOWLEDGE_FILES - files_seen)
        listed = files[:remaining_slots]
        omitted = files[remaining_slots:]
        if omitted:
            truncated_total = True

        lines.append("inventario:")
        for entry in listed:
            kind = "texto" if _is_text_path(entry.path) else "binario"
            size = f"{entry.size_bytes} B" if entry.size_bytes is not None else "—"
            lines.append(f"  - [{kind}] {entry.path}  ({size})")
            index.append(entry.path)
        if omitted:
            lines.append(f"  … {len(omitted)} fichero(s) más omitidos (tope {MAX_KNOWLEDGE_FILES})")
        files_seen += len(listed)

        for entry in listed:
            if not _is_text_path(entry.path):
                continue
            if knowledge_chars >= MAX_KNOWLEDGE_CHARS:
                truncated_total = True
                lines.append(f"(contenido omitido, tope {MAX_KNOWLEDGE_CHARS} caracteres: {entry.path})")
                continue
            body, note = _load_text_file(storage, entry.path)
            if note:
                lines.extend(["", f"----- FILE {entry.path} ({note}) -----", body])
                continue
            room = MAX_KNOWLEDGE_CHARS - knowledge_chars
            if len(body) > MAX_FILE_CHARS:
                body = body[:MAX_FILE_CHARS] + f"\n… [truncado a {MAX_FILE_CHARS} caracteres]"
            if len(body) > room:
                body = body[:room] + "\n… [truncado: tope total de knowledge del dump]"
                truncated_total = True
            knowledge_chars += len(body)
            lines.extend(["", f"----- FILE {entry.path} -----", body])

    if truncated_total:
        lines.extend(
            [
                "",
                "(aviso: el dump de knowledge se truncó por tamaño o número de ficheros)",
            ]
        )
    return lines, index


def _walk_knowledge_files(storage, prefix: str) -> list[KnowledgeEntry]:
    files: list[KnowledgeEntry] = []
    pending = [folder_prefix(prefix)]
    seen: set[str] = set()
    while pending and len(files) < MAX_KNOWLEDGE_FILES:
        current = pending.pop(0)
        if current in seen:
            continue
        seen.add(current)
        for entry in storage.list(current):
            if entry.is_folder:
                pending.append(folder_prefix(entry.path))
            else:
                files.append(entry)
    files.sort(key=lambda item: item.path)
    return files


def _load_text_file(storage, path: str) -> tuple[str, str | None]:
    try:
        raw = storage.load(path)
    except KnowledgeStorageError as exc:
        return f"(no se pudo leer: {exc})", "error"
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return f"(no es UTF-8; {len(raw)} bytes)", "binario"
    return text.rstrip() or "(vacío)", None


def _is_text_path(path: str) -> bool:
    lower = path.lower()
    return any(lower.endswith(ext) for ext in TEXT_EXTENSIONS)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


def _csv(values: list[Any] | None) -> str:
    if not values:
        return "(vacío)"
    return ", ".join(str(v) for v in values)


def _bullets(values: list[Any] | None) -> str:
    items = [str(v).strip() for v in (values or []) if str(v).strip()]
    if not items:
        return "(vacío)"
    return "\n".join(f"- {item}" for item in items)
