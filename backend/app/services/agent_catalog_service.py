"""Catálogo de agentes — lectura, alta, actualización y borrado."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.logger import get_logger
from app.core.mcp_access import (
    MCP_ACCESS_ALL,
    MCP_ACCESS_CUSTOM,
    MCP_ACCESS_FULL,
    MCP_ACCESS_NONE,
    access_allows_tool,
)
from app.core.mcp_governance import is_offered_to_model
from app.models.agent import Agent, AgentMcpGrant, AgentMcpToolGrant, agent_knowledge, agent_skills
from app.models.agent_access import AgentAccess
from app.models.agent_run import (
    RUN_STATUS_RUNNING,
    AgentRun,
    AgentRunApproval,
    AgentRunStep,
    RunFile,
)
from app.models.knowledge_area import AgentKnowledgeGrant
from app.models.llm_usage import LlmUsageEvent
from app.models.audit_event import AuditEvent
from app.models.conversation import ConversationMessage, ConversationSession
from app.models.conversation_file import ConversationFile
from app.models.inbox_item import InboxItem
from app.models.mcp_server import McpServer
from app.models.skill import Skill
from app.schemas.platform import AgentBriefOut, AgentMcpGrantOut, AgentMcpToolItem, AgentOut
from app.services.agent_tool_access import normalize_agent_access_level

VALID_ACCESS_LEVELS = frozenset({MCP_ACCESS_NONE, MCP_ACCESS_ALL, MCP_ACCESS_FULL, MCP_ACCESS_CUSTOM, "read"})
STATUS_ARCHIVED = "archivado"
STATUS_PROTOTYPE = "prototipo"

logger = get_logger(__name__)


def is_archived(agent: Agent) -> bool:
    return agent.status == STATUS_ARCHIVED


class AgentDeleteBlockedError(Exception):
    """El agente tiene un ciclo ejecutándose con lease vivo y no puede eliminarse todavía."""


def slugify_name(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^\w\s-]", "", text.lower())
    text = re.sub(r"[-\s]+", "_", text).strip("_")
    return text or "agent"


def unique_agent_slug(db: Session, name: str) -> str:
    base = slugify_name(name)
    slug = base
    suffix = 2
    while db.query(Agent).filter(Agent.slug == slug).first():
        slug = f"{base}_{suffix}"
        suffix += 1
    return slug


def _agent_brief(agent: Agent) -> AgentBriefOut:
    from app.services.owner_user_service import owner_user_id_out

    return AgentBriefOut(
        slug=agent.slug,
        name=agent.name,
        icon=agent.icon,
        type=agent.type,
        mode=agent.mode,
        status=agent.status,
        enabled=agent.enabled,
        owner_user_id=owner_user_id_out(agent),
        owner=agent.owner,
        alcance=agent.alcance or [],
    )


def _tool_items_for_server(
    server: McpServer,
    level: str,
    allowed_tool_ids: set[str],
) -> list[AgentMcpToolItem]:
    items: list[AgentMcpToolItem] = []
    for tool in server.tools or []:
        if not is_offered_to_model(tool.governance):
            continue
        allowed = access_allows_tool(
            level, tool.id, allowed_tool_ids, governance=tool.governance
        )
        items.append(
            AgentMcpToolItem(
                id=tool.id,
                name=tool.name,
                description=tool.description,
                allowed=allowed,
                governance=tool.governance or "",
            )
        )
    return items


def _mcp_grants_out(
    agent: Agent,
    all_servers: list[McpServer],
    allowed_tool_ids: set[str] | None = None,
) -> list[AgentMcpGrantOut]:
    if allowed_tool_ids is None:
        allowed_tool_ids = {tg.mcp_tool_id for tg in agent.mcp_tool_grants or []}
    grant_by_server_id = {g.mcp_server_id: g for g in agent.mcp_grants}
    items: list[AgentMcpGrantOut] = []
    for server in sorted(all_servers, key=lambda s: s.name):
        grant = grant_by_server_id.get(server.id)
        raw_level = grant.access_level if grant else MCP_ACCESS_NONE
        level = normalize_agent_access_level(raw_level)
        tools = _tool_items_for_server(server, level, allowed_tool_ids)
        granted = level != MCP_ACCESS_NONE and (
            level == MCP_ACCESS_ALL or any(t.allowed for t in tools)
        )
        items.append(
            AgentMcpGrantOut(
                mcp_server_id=server.id,
                mcp_slug=server.slug,
                mcp_name=server.name,
                access_level=level,
                server_enabled=server.status == "activo",
                granted=granted,
                tools=tools,
            )
        )
    return items


def agent_to_out(agent: Agent, all_servers: list[McpServer] | None = None, db: Session | None = None) -> AgentOut:
    if all_servers is None:
        all_servers = []
    allowed_tool_ids = {tg.mcp_tool_id for tg in agent.mcp_tool_grants or []}
    grants = _mcp_grants_out(agent, all_servers, allowed_tool_ids)
    mcp_names = [g.mcp_name for g in grants if g.granted]
    knowledge_grants: list[dict[str, str]] = []
    if db is not None:
        from app.services.knowledge_area_service import agent_knowledge_grants_out

        knowledge_grants = agent_knowledge_grants_out(db, agent)
    return AgentOut(
        **_agent_brief(agent).model_dump(),
        mission=agent.mission,
        reglas=agent.reglas or [],
        response_config=agent.response_config or {},
        trigger_config=agent.trigger_config,
        checkpoint_config=agent.checkpoint_config,
        routing_users=agent.routing_users or [],
        skill_slugs=[s.slug for s in agent.skills],
        knowledge_grants=knowledge_grants,
        mcp_servers=mcp_names,
        mcp_grants=grants,
        llm_deployment=agent.llm_deployment,
    )


def list_agents(db: Session, *, include_archived: bool = False) -> list[Agent]:
    query = db.query(Agent)
    if not include_archived:
        query = query.filter(Agent.status != STATUS_ARCHIVED)
    return query.order_by(Agent.name).all()


def archive_agent(db: Session, agent: Agent) -> Agent:
    """Oculta el agente del registro y de la bandeja; conserva ciclos y conversaciones."""
    if agent.status != STATUS_ARCHIVED:
        agent.status = STATUS_ARCHIVED
        agent.enabled = False
        agent.updated_at = datetime.utcnow()
        db.commit()
    return get_agent(db, agent.slug)  # type: ignore[return-value]


def restore_agent(db: Session, agent: Agent) -> Agent:
    """Devuelve un agente archivado al catálogo (prototipo, activo en bandeja)."""
    if agent.status == STATUS_ARCHIVED:
        agent.status = STATUS_PROTOTYPE
        agent.enabled = True
        agent.updated_at = datetime.utcnow()
        db.commit()
    return get_agent(db, agent.slug)  # type: ignore[return-value]


def get_agent(db: Session, slug: str) -> Agent | None:
    from app.models.knowledge_area import AgentKnowledgeGrant

    return (
        db.query(Agent)
        # selectinload, no joinedload: cuatro colecciones unidas en una sola consulta multiplican
        # las filas (skills × conocimiento × tools concedidas × tools de cada conector): con 2bajocero
        # eran segundos por abrir o guardar la ficha de un agente.
        .options(
            selectinload(Agent.skills),
            selectinload(Agent.knowledge_grants).joinedload(AgentKnowledgeGrant.area),
            selectinload(Agent.mcp_tool_grants),
            selectinload(Agent.mcp_grants)
            .joinedload(AgentMcpGrant.mcp_server)
            .selectinload(McpServer.tools),
        )
        .filter(Agent.slug == slug)
        .first()
    )


def list_all_mcp_servers(db: Session) -> list[McpServer]:
    return (
        db.query(McpServer)
        .options(joinedload(McpServer.tools))
        .order_by(McpServer.name)
        .all()
    )


def sync_mcp_grants(db: Session, agent: Agent, grants: list[dict[str, Any]]) -> None:
    servers = db.query(McpServer).options(joinedload(McpServer.tools)).all()
    servers_by_slug = {s.slug: s for s in servers}
    grant_by_server_id = {g.mcp_server_id: g for g in agent.mcp_grants}
    tool_grant_by_tool_id = {tg.mcp_tool_id: tg for tg in agent.mcp_tool_grants or []}

    for item in grants:
        slug = (item.get("mcp_slug") or "").strip()
        raw_level = (item.get("access_level") or MCP_ACCESS_NONE).strip().lower()
        if raw_level not in VALID_ACCESS_LEVELS:
            raise ValueError(f"Nivel de acceso MCP inválido para '{slug}': {raw_level}")
        level = normalize_agent_access_level(raw_level)
        server = servers_by_slug.get(slug)
        if not server:
            raise ValueError(f"Conector MCP no encontrado: {slug}")

        grant = grant_by_server_id.get(server.id)
        if grant is None and level != MCP_ACCESS_NONE:
            grant = AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id, access_level=level)
            db.add(grant)
            grant_by_server_id[server.id] = grant
        elif grant is not None:
            grant.access_level = level

        server_tool_ids = {t.id for t in server.tools or []}
        tool_ids_raw = item.get("tool_ids") or []
        if level == MCP_ACCESS_CUSTOM and not tool_ids_raw:
            raise ValueError(
                f"El conector '{slug}' en modo personalizado requiere al menos una tool seleccionada."
            )
        desired_tool_ids = (
            {tid for tid in tool_ids_raw if tid in server_tool_ids}
            if level == MCP_ACCESS_CUSTOM
            else set()
        )
        if level == MCP_ACCESS_CUSTOM and not desired_tool_ids:
            raise ValueError(f"Ninguna tool válida seleccionada para el conector '{slug}'.")

        for tool_id in server_tool_ids:
            existing = tool_grant_by_tool_id.get(tool_id)
            if tool_id in desired_tool_ids and existing is None:
                db.add(AgentMcpToolGrant(agent_id=agent.id, mcp_tool_id=tool_id))
                tool_grant_by_tool_id[tool_id] = AgentMcpToolGrant(
                    agent_id=agent.id, mcp_tool_id=tool_id
                )
            elif tool_id not in desired_tool_ids and existing is not None:
                db.delete(existing)
                tool_grant_by_tool_id.pop(tool_id, None)


def sync_skills(db: Session, agent: Agent, slugs: list[str]) -> None:
    skills: list[Skill] = []
    for raw in slugs:
        slug = raw.strip()
        if not slug:
            continue
        skill = db.query(Skill).filter(Skill.slug == slug).first()
        if not skill:
            raise ValueError(f"Capacidad no encontrada: {slug}")
        skills.append(skill)
    agent.skills = skills


def sync_knowledge_grants(db: Session, agent: Agent, grants: list[dict[str, Any]]) -> None:
    from app.services.knowledge_area_service import sync_agent_knowledge_grants

    normalized = [
        g.model_dump() if hasattr(g, "model_dump") else dict(g) for g in grants
    ]
    sync_agent_knowledge_grants(db, agent, normalized)


def _apply_scalar_updates(agent: Agent, data: dict[str, Any], db: Session) -> None:
    if "name" in data and data["name"] is not None:
        name = data["name"].strip()
        if not name:
            raise ValueError("El nombre del agente no puede estar vacío")
        agent.name = name

    if "icon" in data:
        agent.icon = data["icon"]

    if "owner_user_id" in data or "owner" in data:
        from app.services.owner_user_service import apply_owner_from_payload

        apply_owner_from_payload(db, agent, data)

    if "alcance" in data and data["alcance"] is not None:
        agent.alcance = data["alcance"]

    if "mission" in data and data["mission"] is not None:
        agent.mission = data["mission"].strip() or None

    if "reglas" in data and data["reglas"] is not None:
        reglas = [r.strip() for r in data["reglas"] if isinstance(r, str) and r.strip()]
        agent.reglas = reglas

    if "enabled" in data and data["enabled"] is not None:
        agent.enabled = bool(data["enabled"])

    if "trigger_config" in data and data["trigger_config"] is not None:
        tc = data["trigger_config"]
        if hasattr(tc, "model_dump"):
            tc = tc.model_dump(exclude_unset=True, exclude_none=True)
        if isinstance(tc, dict):
            agent.trigger_config = {**(agent.trigger_config or {}), **tc}

    if "response_config" in data and data["response_config"] is not None:
        rc = data["response_config"]
        if hasattr(rc, "model_dump"):
            rc = rc.model_dump(exclude_unset=True, exclude_none=True)
        if isinstance(rc, dict) and rc:
            agent.response_config = {**(agent.response_config or {}), **rc}

    if "checkpoint_config" in data and data["checkpoint_config"] is not None:
        cc = data["checkpoint_config"]
        # Se sustituye entero (no merge): 'type' gobierna el modo ejecutable.
        if isinstance(cc, dict):
            agent.checkpoint_config = cc

    if "llm_deployment" in data:
        from app.services.llm.agent_limits import normalize_llm_deployment

        agent.llm_deployment = normalize_llm_deployment(data.get("llm_deployment"))


def _initial_llm_deployment(data: dict[str, Any]) -> str | None:
    from app.services.llm.agent_limits import normalize_llm_deployment

    return normalize_llm_deployment(data.get("llm_deployment"))


def _validate_run_preconditions(db: Session, agent: Agent) -> None:
    """B2 · Cada tool nombrada en las paradas obligatorias debe existir entre las
    concedidas al agente. Un typo o un grant revocado dejaría la parada sin
    efecto en silencio, con la interfaz diciendo que está puesta."""
    cfg = agent.checkpoint_config if isinstance(agent.checkpoint_config, dict) else {}
    if not cfg.get("tool_preconditions"):
        return
    from app.services.agent_run_engine import unknown_precondition_tools

    # Los grants recién sincronizados aún no están en las relaciones cargadas.
    db.flush()
    db.expire(agent)
    missing = unknown_precondition_tools(agent)
    if missing:
        raise ValueError(
            "Las paradas obligatorias nombran tools que el agente no tiene concedidas: "
            f"{', '.join(missing)}. Concede la tool (con su conector activo) o corrige el nombre."
        )


def create_agent(db: Session, data: dict[str, Any], creator: Any | None = None) -> Agent:
    from app.services.plan_service import check_can_add_agent

    check_can_add_agent(db)  # límite del plan de la empresa (ValueError → 400)
    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("El nombre del agente es obligatorio")

    slug = unique_agent_slug(db, name)
    reglas = [r.strip() for r in (data.get("reglas") or []) if isinstance(r, str) and r.strip()]
    response_config = data.get("response_config") or {}
    if hasattr(response_config, "model_dump"):
        response_config = response_config.model_dump(exclude_unset=True, exclude_none=True)

    agent = Agent(
        slug=slug,
        name=name,
        icon=data.get("icon"),
        type=data.get("type") or "own",
        mode=data.get("mode") or "reactive",
        alcance=data.get("alcance") or [],
        status=STATUS_PROTOTYPE,
        enabled=bool(data.get("enabled", True)),
        mission=(data.get("mission") or "").strip() or None,
        reglas=reglas,
        response_config=response_config if isinstance(response_config, dict) else {},
        trigger_config=data.get("trigger_config") if isinstance(data.get("trigger_config"), dict) else None,
        checkpoint_config=data.get("checkpoint_config") if isinstance(data.get("checkpoint_config"), dict) else None,
        llm_deployment=_initial_llm_deployment(data),
    )
    db.add(agent)
    db.flush()

    if "owner_user_id" in data or "owner" in data:
        from app.services.owner_user_service import apply_owner_from_payload

        apply_owner_from_payload(db, agent, data)

    if data.get("mcp_grants"):
        sync_mcp_grants(db, agent, data["mcp_grants"])
    _auto_grant_default_servers(db, agent)
    if data.get("skill_slugs") is not None:
        sync_skills(db, agent, data["skill_slugs"])
    if data.get("knowledge_grants") is not None:
        sync_knowledge_grants(db, agent, data["knowledge_grants"])

    if creator is not None:
        from app.services.agent_access_service import LEVEL_EDIT, grant_user

        grant_user(db, agent, creator, LEVEL_EDIT)

    _validate_run_preconditions(db, agent)
    agent.updated_at = datetime.utcnow()
    db.commit()
    return get_agent(db, slug)  # type: ignore[return-value]


def update_agent(db: Session, agent: Agent, data: dict[str, Any]) -> Agent:
    if is_archived(agent):
        raise ValueError("No se puede editar un agente archivado. Restáuralo primero.")
    _apply_scalar_updates(agent, data, db)

    if "mcp_grants" in data and data["mcp_grants"] is not None:
        sync_mcp_grants(db, agent, data["mcp_grants"])

    if "skill_slugs" in data and data["skill_slugs"] is not None:
        sync_skills(db, agent, data["skill_slugs"])

    if "knowledge_grants" in data and data["knowledge_grants"] is not None:
        sync_knowledge_grants(db, agent, data["knowledge_grants"])

    _validate_run_preconditions(db, agent)
    agent.updated_at = datetime.utcnow()
    db.commit()
    return get_agent(db, agent.slug)  # type: ignore[return-value]


def duplicate_agent(db: Session, agent: Agent, creator: Any | None = None) -> Agent:
    payload = {
        "name": f"{agent.name} (copia)",
        "icon": agent.icon,
        "type": agent.type,
        "mode": agent.mode,
        "owner_user_id": agent.owner_user_id,
        "alcance": list(agent.alcance or []),
        "mission": agent.mission,
        "reglas": list(agent.reglas or []),
        "enabled": False,
        "skill_slugs": [s.slug for s in agent.skills],
        "knowledge_grants": [
            {"area_slug": g.area.slug, "access_level": g.access_level}
            for g in agent.knowledge_grants or []
            if g.area
        ],
        "response_config": dict(agent.response_config or {}),
        "trigger_config": dict(agent.trigger_config or {}) if agent.trigger_config else None,
        "llm_deployment": agent.llm_deployment,
        "mcp_grants": [
            {
                "mcp_slug": g.mcp_server.slug,
                "access_level": g.access_level,
                "tool_ids": [
                    tg.mcp_tool_id
                    for tg in agent.mcp_tool_grants
                    if tg.mcp_tool and tg.mcp_tool.server_id == g.mcp_server_id
                ],
            }
            for g in agent.mcp_grants
            if g.mcp_server
        ],
    }
    return create_agent(db, payload, creator=creator)


def _collect_history_blob_refs(db: Session, session_ids: list, run_ids: list) -> list[str]:
    """Referencias de blobs del historial (ficheros, trazas, resultados de pasos)."""
    refs: list[str] = []
    if session_ids:
        rows = (
            db.query(ConversationFile.storage_ref)
            .filter(ConversationFile.session_id.in_(session_ids), ConversationFile.storage_ref.isnot(None))
            .all()
        )
        refs.extend(r[0] for r in rows)
    if run_ids:
        rows = (
            db.query(RunFile.storage_ref)
            .filter(
                RunFile.run_id.in_(run_ids),
                RunFile.storage_ref.isnot(None),
                RunFile.purged_at.is_(None),
            )
            .all()
        )
        refs.extend(r[0] for r in rows)
        from app.services.mcp_artifacts import tool_result_storage_ref
        from app.services.run_trace_service import trace_storage_ref

        refs.extend(trace_storage_ref(str(rid)) for rid in run_ids)
        step_rows = (
            db.query(AgentRunStep.run_id, AgentRunStep.seq)
            .filter(AgentRunStep.run_id.in_(run_ids), AgentRunStep.kind == "tool_call")
            .all()
        )
        refs.extend(tool_result_storage_ref(str(rid), int(seq)) for rid, seq in step_rows)
    return refs


def _purge_history_blobs(refs: list[str]) -> None:
    """Borra binarios del almacén; mejor esfuerzo, un blob huérfano no bloquea la baja."""
    if not refs:
        return
    from app.services.run_file_storage import get_run_file_storage

    storage = get_run_file_storage()
    for ref in refs:
        try:
            storage.delete(ref)
        except Exception as exc:
            logger.warning("No se pudo borrar el blob %s al eliminar el agente: %s", ref, exc)


def _has_live_running_cycle(db: Session, agent_id: str) -> bool:
    """True si el motor tiene un lease vigente sobre un ciclo running de este agente."""
    now = datetime.utcnow()
    return (
        db.query(AgentRun)
        .filter(
            AgentRun.agent_id == agent_id,
            AgentRun.status == RUN_STATUS_RUNNING,
            AgentRun.lock_owner.isnot(None),
            AgentRun.lock_expires_at.isnot(None),
            AgentRun.lock_expires_at > now,
        )
        .count()
        > 0
    )


def delete_agent(db: Session, agent: Agent) -> None:
    """Baja definitiva del agente con su historial (conversaciones y ciclos).

    Confirma la transacción y después borra los binarios del historial.
    """
    blob_refs = delete_agent_rows(db, agent)
    db.commit()
    # Tras confirmar la baja en BD, limpiar binarios; si falla, quedan huérfanos
    # inofensivos (se registra aviso), nunca una baja a medias.
    _purge_history_blobs(blob_refs)


def delete_agent_rows(db: Session, agent: Agent) -> list[str]:
    """Borra el agente y su historial SIN confirmar; devuelve los binarios a purgar.

    Para cargas masivas en una sola transacción (p. ej. sustituir la organización):
    quien llama confirma y, solo entonces, purga los binarios devueltos.

    Los ciclos abiertos (espera, pausa, cierre propuesto, running sin lease)
    se eliminan con el agente. Solo se bloquea si el motor está avanzando un
    ciclo con lease vivo: borrar esas filas a mitad de ronda rompería la
    ejecución en curso.
    """
    if _has_live_running_cycle(db, agent.id):
        raise AgentDeleteBlockedError(
            "No se puede eliminar: el agente tiene un ciclo ejecutándose ahora mismo. "
            "Espera a que termine o aborta ese ciclo y vuelve a intentarlo."
        )

    session_ids = [
        row[0]
        for row in db.query(ConversationSession.id)
        .filter(ConversationSession.agent_id == agent.id)
        .all()
    ]
    run_ids = [
        row[0] for row in db.query(AgentRun.id).filter(AgentRun.agent_id == agent.id).all()
    ]
    blob_refs = _collect_history_blob_refs(db, session_ids, run_ids)

    # Inbox: los ítems ligados al historial que se borra se van con él; el resto
    # solo se desvincula del agente.
    if session_ids:
        db.query(InboxItem).filter(InboxItem.session_id.in_(session_ids)).delete(
            synchronize_session=False
        )
    if run_ids:
        db.query(InboxItem).filter(InboxItem.run_id.in_(run_ids)).delete(
            synchronize_session=False
        )
    db.query(InboxItem).filter(InboxItem.agent_id == agent.id).update(
        {InboxItem.agent_id: None},
        synchronize_session=False,
    )

    # Conservar auditoría y uso LLM desvinculados: SQL Server no permite borrar
    # con FK NO ACTION aunque el modelo declare SET NULL.
    if session_ids:
        db.query(AuditEvent).filter(AuditEvent.session_id.in_(session_ids)).update(
            {AuditEvent.session_id: None},
            synchronize_session=False,
        )
        db.query(LlmUsageEvent).filter(LlmUsageEvent.conversation_id.in_(session_ids)).update(
            {LlmUsageEvent.conversation_id: None},
            synchronize_session=False,
        )
    if run_ids:
        db.query(LlmUsageEvent).filter(LlmUsageEvent.run_id.in_(run_ids)).update(
            {LlmUsageEvent.run_id: None},
            synchronize_session=False,
        )
    db.query(AuditEvent).filter(AuditEvent.agent_id == agent.id).update(
        {AuditEvent.agent_id: None},
        synchronize_session=False,
    )
    db.query(LlmUsageEvent).filter(LlmUsageEvent.agent_id == agent.id).update(
        {LlmUsageEvent.agent_id: None},
        synchronize_session=False,
    )

    # Conversaciones: hijos primero (las FK no tienen ON DELETE CASCADE en BD).
    if session_ids:
        db.query(ConversationMessage).filter(
            ConversationMessage.session_id.in_(session_ids)
        ).delete(synchronize_session=False)
        db.query(ConversationFile).filter(ConversationFile.session_id.in_(session_ids)).delete(
            synchronize_session=False
        )
        db.query(ConversationSession).filter(ConversationSession.id.in_(session_ids)).delete(
            synchronize_session=False
        )

    # Ciclos: pasos, aprobaciones y ficheros primero.
    if run_ids:
        db.query(AgentRunStep).filter(AgentRunStep.run_id.in_(run_ids)).delete(
            synchronize_session=False
        )
        db.query(AgentRunApproval).filter(AgentRunApproval.run_id.in_(run_ids)).delete(
            synchronize_session=False
        )
        db.query(RunFile).filter(RunFile.run_id.in_(run_ids)).delete(synchronize_session=False)
        db.query(AgentRun).filter(AgentRun.id.in_(run_ids)).delete(synchronize_session=False)

    # Tablas de unión y grants: varias FK son NO ACTION en BD.
    db.execute(agent_skills.delete().where(agent_skills.c.agent_id == agent.id))
    db.execute(agent_knowledge.delete().where(agent_knowledge.c.agent_id == agent.id))
    db.query(AgentMcpToolGrant).filter(AgentMcpToolGrant.agent_id == agent.id).delete(
        synchronize_session=False
    )
    db.query(AgentMcpGrant).filter(AgentMcpGrant.agent_id == agent.id).delete(
        synchronize_session=False
    )
    db.query(AgentKnowledgeGrant).filter(AgentKnowledgeGrant.agent_id == agent.id).delete(
        synchronize_session=False
    )
    db.query(AgentAccess).filter(AgentAccess.agent_id == agent.id).delete(
        synchronize_session=False
    )
    db.expire(agent)

    db.delete(agent)
    db.flush()
    return blob_refs


def _auto_grant_default_servers(db: Session, agent: Agent) -> None:
    """CWP 8.0: todo agente nace con acceso a los conectores por defecto
    (utils → Mis documentos, ficheros y workspace DB de su departamento)."""
    from app.models.mcp_server import McpServer

    default_slugs = ("utils",)
    granted = {g.mcp_server_id for g in agent.mcp_grants or []}
    granted |= {
        g.mcp_server_id
        for g in db.new
        if isinstance(g, AgentMcpGrant) and g.agent_id == agent.id
    }
    for slug in default_slugs:
        server = db.query(McpServer).filter(McpServer.slug == slug).first()
        if server and server.id not in granted:
            db.add(AgentMcpGrant(agent_id=agent.id, mcp_server_id=server.id,
                                 access_level="all", tenant_id=agent.tenant_id))
