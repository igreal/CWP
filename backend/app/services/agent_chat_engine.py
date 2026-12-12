"""Motor de chat por agente: LLM (Ollama local / OpenAI-compatible / Azure) + tools MCP (sin fallbacks por keywords)."""
from __future__ import annotations

import contextlib
import json
import re
import threading
import time
import contextvars
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator

from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import settings
from app.core.logger import ErrorCodes, get_logger
from app.core.mcp_access import MCP_ACCESS_CUSTOM, MCP_ACCESS_NONE
from app.models.agent import Agent, AgentMcpGrant
from app.models.conversation import ConversationMessage, ConversationSession
from app.models.mcp_server import McpServer
from app.models.user import User
from app.services.llm.agent_system_prompt import build_agent_system_prompt
from app.services.llm.chat_progress_labels import tool_progress_label
from app.services.llm.foundry_client import chat_completion, get_azure_openai_client, tool_call_payload
from app.services.llm.llm_usage_service import (
    LLM_SURFACE_CHAT,
    LlmUsageContext,
    maybe_record_llm_usage,
)
from app.services.llm.tool_schema_builder import build_openai_tools, coerce_tool_args, required_args_error
from app.services.published_examples import published_examples_args_error
from app.services.mcp_client import call_mcp_tool
from app.services.chat_markdown import html_to_plain, markdown_to_safe_html
from app.services.chat_types import ChatTurnResult, trace_html
from app.services.mcp_tool_cache import get_cached, set_cached
from app.services.pii_sanitize import sanitize_html_pii
from app.services.response_composer import compose_content_blocks
from app.services.conversation_file_service import file_blocks_from_tool_payloads
from app.services.agent_tool_access import normalize_agent_access_level, resolve_agent_tool_access
from app.services.knowledge_access import (
    combine_knowledge_access,
    resolve_agent_knowledge_access,
    resolve_user_knowledge_access,
)
from app.services.knowledge_tools import (
    KNOWLEDGE_TOOL_NAMES,
    build_knowledge_tool_schemas,
    execute_knowledge_tool,
)
from app.services.user_tool_access import UserToolAccess, resolve_user_tool_access
from app.services.search_context_helpers import (
    infer_search_ctx_from_user_text,
    looks_like_prinex_code,
    merge_search_ctx,
    search_ctx_from_tool_args,
    serialize_search_ctx,
)
from app.services.tool_result_llm import (
    LLM_TOOL_RESULT_MAX_CHARS,
    compact_tool_result_for_llm,
)

logger = get_logger(__name__)

# Azure Front Door / ingress cortan idle ~30 s. 15 s deja margen si hay buffering.
KEEPALIVE_INTERVAL_S = 15
# Resultado de tool que se reinyecta al modelo. Un JSON enorme hincha el
# siguiente completion y dispara CHAT_LLM_TIMEOUT.
_MAX_TOOL_CONTENT_CHARS = LLM_TOOL_RESULT_MAX_CHARS
_DEFAULT_MAX_TOOLS_PER_ROUND = settings.CHAT_LLM_MAX_TOOLS_PER_ROUND


def _error_result(
    message: str,
    *,
    detail: str = "",
    result: str = "Error",
    error_code: str | None = None,
) -> ChatTurnResult:
    audit_detail = detail or message[:80]
    if error_code:
        audit_detail = f"{error_code} · {audit_detail}"
    return ChatTurnResult(
        content_html=markdown_to_safe_html(message),
        audit_action="consulta · motor no disponible",
        audit_detail=audit_detail[:200],
        audit_result=result,
    )


def _log_chat_failure(
    exc: Exception,
    *,
    correlation_id: str | None = None,
    session_id: str | None = None,
    agent_slug: str | None = None,
    user_preview: str | None = None,
    tools_trace: list[str] | None = None,
) -> str:
    """Registra fallo del motor con contexto operativo. Devuelve referencia para auditoría."""
    exc_type = type(exc).__name__
    exc_msg = str(exc)[:300]
    error_code = ErrorCodes.CHAT_ENGINE_ERROR
    low = exc_msg.lower()
    if _is_transient_error(exc):
        error_code = ErrorCodes.CHAT_LLM_TIMEOUT
    elif any(token in low for token in ("mcp", "sse", "connection refused")):
        error_code = ErrorCodes.CHAT_MCP_ERROR
    elif any(token in low for token in ("openai", "azure", "ollama", "deployment", "model", "authentication")):
        error_code = ErrorCodes.CHAT_LLM_ERROR

    logger.error(
        "Fallo motor de chat del agente",
        error_code=error_code,
        extra_data={
            "correlation_id": correlation_id,
            "session_id": session_id,
            "agent_slug": agent_slug,
            "user_preview": (user_preview or "")[:80],
            "exc_type": exc_type,
            "exc_message": exc_msg,
            "tools_trace": tools_trace or [],
        },
        exc_info=exc,
    )
    return f"{error_code} · {exc_type}: {exc_msg[:100]}"


def _load_agent_with_grants(db: Session, agent: Agent | None) -> Agent | None:
    if agent is None:
        return None
    from app.models.knowledge_area import AgentKnowledgeGrant

    return (
        db.query(Agent)
        .options(
            # selectinload: un IN por colección. Con joinedload, agentes con muchos
            # grants (Mini-yo: 43 conectores × tools × skills) generan un producto
            # cartesiano que tardaba ~22 s por consulta de chat.
            selectinload(Agent.mcp_grants)
            .joinedload(AgentMcpGrant.mcp_server)
            .selectinload(McpServer.tools),
            selectinload(Agent.mcp_tool_grants),
            selectinload(Agent.skills),
            selectinload(Agent.knowledge_grants).joinedload(AgentKnowledgeGrant.area),
        )
        .filter(Agent.id == agent.id)
        .first()
    )


def _agent_servers(agent: Agent) -> dict[str, McpServer]:
    allowed_tool_ids = {tg.mcp_tool_id for tg in agent.mcp_tool_grants or []}
    out: dict[str, McpServer] = {}
    for grant in agent.mcp_grants:
        level = normalize_agent_access_level(grant.access_level)
        if level == MCP_ACCESS_NONE or not grant.mcp_server:
            continue
        server = grant.mcp_server
        if server.status != "activo":
            continue
        if level == MCP_ACCESS_CUSTOM and not any(
            t.id in allowed_tool_ids for t in (server.tools or [])
        ):
            continue
        out[server.slug] = server
    return out


def _combined_tool_allowed(
    agent_access,
    user_access: UserToolAccess,
) -> Callable[..., bool]:
    def is_tool_allowed(tool, server: McpServer) -> bool:
        return agent_access.is_tool_allowed(tool, server) and user_access.is_tool_allowed(
            tool, server
        )

    return is_tool_allowed


def _attachment_names(msg: ConversationMessage) -> list[str]:
    names: list[str] = []
    for block in msg.content_blocks or []:
        if isinstance(block, dict) and block.get("type") == "file":
            name = str(block.get("nombre") or block.get("file_id") or "").strip()
            if name:
                names.append(name)
    return names


def _build_history(messages: list[ConversationMessage], limit: int = 12) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for msg in messages:
        if msg.role not in ("user", "agent"):
            continue
        plain = html_to_plain(msg.content_html)
        files = _attachment_names(msg)
        if files:
            suffix = "[Adjuntos: " + ", ".join(files) + "]"
            plain = f"{plain} {suffix}".strip() if plain else suffix
        if not plain:
            continue
        role = "user" if msg.role == "user" else "assistant"
        items.append({"role": role, "content": plain})
    return items[-limit:]


def _assistant_message_dump(message, tool_calls: list[Any] | None = None) -> dict[str, Any]:
    calls = tool_calls if tool_calls is not None else message.tool_calls
    payload: dict[str, Any] = {"role": "assistant", "content": message.content}
    if calls:
        payload["tool_calls"] = [tool_call_payload(tc) for tc in calls]
    return payload


def _cap_tool_calls(tool_calls: list[Any] | None, max_n: int) -> tuple[list[Any], int]:
    """Recorta tool_calls de un turno. Devuelve (aceptadas, descartadas)."""
    limit = max_n if isinstance(max_n, int) and max_n >= 1 else _DEFAULT_MAX_TOOLS_PER_ROUND
    calls = list(tool_calls or [])
    if len(calls) <= limit:
        return calls, 0
    return calls[:limit], len(calls) - limit


def _clip_tool_content(content: str, *, limit: int | None = None) -> str:
    from app.services.platform_runtime_settings import get_int

    cap = limit if limit is not None else get_int("chat_llm_tool_result_max_chars")
    return compact_tool_result_for_llm(content, limit=cap)


def _tool_result_message(tool_call_id: str, content: str) -> dict[str, str]:
    return {
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": _clip_tool_content(content),
    }


def _execute_tool(
    tool_name: str,
    arguments: dict[str, Any],
    registry: dict[str, McpServer],
    *,
    db: Session | None = None,
    run: Any = None,
    session: Any = None,
    agent: Any = None,
    db_lock: Any = None,
) -> tuple[str, str | None, bool]:
    # Varias tools MCP de una misma ronda corren en hilos y comparten la sesión SQLAlchemy:
    # todo lo que toca la BD va bajo db_lock; solo la llamada de red al MCP va en paralelo.
    # (Sin esto: «This session is provisioning a new connection; concurrent operations are
    # not permitted».)
    lock = db_lock if db_lock is not None else contextlib.nullcontext()
    with lock:
        prepared = _prepare_tool_call(tool_name, arguments, registry, db=db, run=run, session=session, agent=agent)
    if prepared[0] == "done":
        return prepared[1]
    _, server, tool, (call_args, cache_args), cacheable, owner = prepared
    result = call_mcp_tool(server, tool_name, call_args)
    with lock:
        from app.services.mcp_artifacts import sanitize_mcp_result

        if db is not None and owner is not None:
            from app.services.mcp_artifacts import ingest_mcp_result

            result = ingest_mcp_result(db, owner, agent, result)
        result = sanitize_mcp_result(result)
        if cacheable:
            set_cached(server.slug, tool_name, cache_args, result)
    trace = f"{server.slug} · {tool_name}"
    return json.dumps(result, ensure_ascii=False, default=str), trace, False


def _prepare_tool_call(
    tool_name: str,
    arguments: dict[str, Any],
    registry: dict[str, McpServer],
    *,
    db: Session | None = None,
    run: Any = None,
    session: Any = None,
    agent: Any = None,
) -> tuple:
    """Fase con BD de una tool: ("done", respuesta) o ("call", server, tool, args_mcp, cacheable, owner)."""
    from app.core.mcp_governance import (
        GOVERNANCE_READ,
        is_offered_to_model,
        normalize_governance,
    )
    from app.services.mcp_artifacts import hydrate_tool_args, sanitize_mcp_result

    server = registry.get(tool_name)
    if not server:
        return "done", (
            json.dumps({"ok": False, "error": f"Tool no autorizada: {tool_name}"}, ensure_ascii=False),
            f"denegada: {tool_name}",
            True,
        )
    tool = next((t for t in (server.tools or []) if t.name == tool_name), None)
    gov = normalize_governance(tool.governance if tool is not None else None)
    if not is_offered_to_model(gov):
        return "done", (
            json.dumps(
                {
                    "ok": False,
                    "error": (
                        f"«{tool_name}» no está clasificada. El motor no la ejecutará "
                        "hasta que un administrador la marque como lectura, "
                        "escritura interna o efecto externo."
                    ),
                },
                ensure_ascii=False,
            ),
            f"sin clasificar: {tool_name}",
            True,
        )
    args = arguments
    if run is not None and db is not None and agent is not None:
        from app.services.citation_guard import literal_args_guard_error

        guard = literal_args_guard_error(db, run, agent, arguments)
        if guard:
            return "done", (json.dumps({"ok": False, "error": guard}, ensure_ascii=False), None, False)
    owner = run if run is not None else session
    if db is not None and owner is not None:
        hydrated, hydrate_error = hydrate_tool_args(db, owner, arguments)
        if hydrate_error:
            return "done", (json.dumps({"ok": False, "error": hydrate_error}, ensure_ascii=False), None, False)
        args = hydrated
    args = coerce_tool_args(tool, args)
    if tool is not None:
        req_error = required_args_error(tool, args)
        if req_error:
            return "done", (
                json.dumps({"ok": False, "error": req_error}, ensure_ascii=False),
                None,
                False,
            )
    example_error = published_examples_args_error(args)
    if example_error:
        return "done", (
            json.dumps({"ok": False, "error": example_error}, ensure_ascii=False),
            None,
            False,
        )
    if not settings.MCP_LIVE_ENABLED:
        return "done", (
            json.dumps(
                {"ok": False, "error": "MCP_LIVE_ENABLED=false — activa MCP para datos reales."},
                ensure_ascii=False,
            ),
            None,
            False,
        )
    cacheable = gov == GOVERNANCE_READ and not args.get("content_base64")
    if cacheable:
        cached = get_cached(server.slug, tool_name, args)
        if cached is not None:
            trace = f"{server.slug} · {tool_name} (caché)"
            return "done", (json.dumps(sanitize_mcp_result(cached), ensure_ascii=False, default=str), trace, False)
    from app.services.integration_service import apply_ctx

    return "call", server, tool, (apply_ctx(db, tool, server, tool_name, args), args), cacheable, owner


def _context_from_tool_args(args: dict[str, Any]) -> str | None:
    for key in ("codigo_prinex", "id", "query"):
        val = args.get(key)
        if val not in (None, ""):
            return str(val)
    frag = args.get("codigo_fragment")
    if frag not in (None, "") and looks_like_prinex_code(str(frag)):
        return str(frag)
    return None


def _is_transient_error(exc: Exception) -> bool:
    text = f"{type(exc).__name__} {exc}".lower()
    markers = ("timeout", "timed out", "connection", "503", "429", "temporarily", "overloaded")
    return any(marker in text for marker in markers)


def _chat_completion_with_retry(
    messages: list[dict[str, Any]],
    *,
    usage_ctx: LlmUsageContext | None = None,
    **kwargs: Any,
):
    """Completión con un reintento transitorio. Persiste uso si hay `usage_ctx`."""
    last_exc: Exception | None = None
    started = time.perf_counter()
    for attempt in range(2):
        try:
            response = chat_completion(messages, task="chat", **kwargs)
            maybe_record_llm_usage(
                response,
                usage_ctx,
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
            return response
        except Exception as exc:
            last_exc = exc
            if attempt == 0 and _is_transient_error(exc):
                logger.warning("Reintentando chat_completion tras error transitorio", exc_info=exc)
                continue
            raise
    if last_exc:
        raise last_exc
    raise RuntimeError("chat_completion sin resultado")


def _classify_chat_error(
    exc: Exception,
    *,
    correlation_id: str | None = None,
    session_id: str | None = None,
    agent_slug: str | None = None,
    user_preview: str | None = None,
    tools_trace: list[str] | None = None,
) -> ChatTurnResult:
    audit_ref = _log_chat_failure(
        exc,
        correlation_id=correlation_id,
        session_id=session_id,
        agent_slug=agent_slug,
        user_preview=user_preview,
        tools_trace=tools_trace,
    )
    detail = str(exc)[:120]
    exc_name = type(exc).__name__
    from app.services.llm.llm_router import LlmModelNotAllowed, LlmQuotaExceeded

    if isinstance(exc, (LlmQuotaExceeded, LlmModelNotAllowed)):
        return _error_result(str(exc), detail=audit_ref, error_code=ErrorCodes.CHAT_LLM_ERROR)
    if not settings.llm_is_azure and (
        "model" in detail.lower() and "not found" in detail.lower()
    ):
        return _error_result(
            f"El modelo configurado no está disponible en {settings.llm_provider}. "
            "Descárgalo (ollama pull <modelo>) o revisa el modelo del agente.",
            detail=audit_ref,
            error_code=ErrorCodes.CHAT_LLM_ERROR,
        )
    if "DefaultAzureCredential" in detail or "ClientAuthenticationError" in exc_name:
        return _error_result(
            "No se pudo autenticar con Azure OpenAI. "
            "Configura AZURE_OPENAI_API_KEY en cwp/.env y reinicia el backend.",
            detail=audit_ref,
            error_code=ErrorCodes.CHAT_LLM_ERROR,
        )
    if _is_transient_error(exc):
        return _error_result(
            "La consulta tardó demasiado o el servicio no respondió. Inténtalo de nuevo en unos segundos.",
            detail=audit_ref,
            error_code=ErrorCodes.CHAT_LLM_TIMEOUT,
        )
    low = detail.lower()
    if any(token in low for token in ("database", "mcp", "sql server", "sql")):
        return _error_result(
            "No pude consultar las bases de datos en este momento. Inténtalo de nuevo en unos segundos.",
            detail=audit_ref,
            error_code=ErrorCodes.CHAT_MCP_ERROR,
        )
    return _error_result(
        "Ha ocurrido un error al procesar tu mensaje. Inténtalo de nuevo en unos segundos.",
        detail=audit_ref,
        error_code=ErrorCodes.CHAT_ENGINE_ERROR,
    )


def _confirm_writes_enabled(agent: Any) -> bool:
    cfg = getattr(agent, "response_config", None)
    return not (isinstance(cfg, dict) and cfg.get("confirm_writes") is False)


def _defer_chat_write(
    tool_name: str,
    args: dict[str, Any],
    registry: dict[str, McpServer],
    *,
    db: Session,
    session: Any,
    agent: Any,
    db_lock: Any = None,
    user: Any = None,
) -> str | None:
    """CWP10: en el chat, una escritura del agente espera la confirmación del usuario."""
    if not _confirm_writes_enabled(agent):
        return None
    server = registry.get(tool_name)
    if server is None:
        return None
    tool = next((t for t in (server.tools or []) if t.name == tool_name), None)
    from app.services.workspace_service import defer_agent_write

    lock = db_lock if db_lock is not None else contextlib.nullcontext()
    with lock:
        content = defer_agent_write(db, session, user, tool_name, server, tool, args)
        if content is not None:
            db.commit()
    return content


def _mcp_app_block(ctx: "_ChatCtx", tool_name: str, tool_args: dict[str, Any], parsed: dict[str, Any],
                   db_lock: Any = None) -> dict[str, Any] | None:
    """MCP Apps: si la tool declara pantalla ``ui://``, la respuesta lleva un bloque para pintarla.

    Las lecturas ORM (server.tools, ui_resource_uri) van bajo db_lock: este código
    corre en el hilo principal mientras los workers del pool usan la misma sesión.
    """
    lock = db_lock if db_lock is not None else contextlib.nullcontext()
    with lock:
        server = ctx.registry.get(tool_name)
        tool = next((t for t in (server.tools or []) if t.name == tool_name), None) if server else None
        uri = getattr(tool, "ui_resource_uri", None)
        if not uri:
            return None
        title = (tool.description or tool_name).strip().split("\n", 1)[0][:120]
        server_slug = server.slug
    raw = json.dumps(parsed, ensure_ascii=False, default=str)
    return {
        "type": "mcp_app",
        "tool": tool_name,
        "server": server_slug,
        "resource_uri": uri,
        "title": title,
        "tool_input": tool_args,
        # Resultados grandes no se guardan en el mensaje: la pantalla los vuelve a pedir.
        "tool_result": parsed if len(raw) <= 200_000 else None,
    }


def _run_tool_call(
    tc: Any,
    registry: dict[str, McpServer],
    *,
    db: Session | None = None,
    run: Any = None,
    session: Any = None,
    agent: Any = None,
    db_lock: Any = None,
    user: Any = None,
) -> tuple[str, str, str | None, str | None, bool]:
    try:
        args = json.loads(tc.function.arguments or "{}")
    except json.JSONDecodeError:
        args = {}
    ctx_hint = _context_from_tool_args(args)
    if run is None and session is not None and db is not None:
        deferred = _defer_chat_write(
            tc.function.name, args, registry, db=db, session=session, agent=agent, db_lock=db_lock, user=user
        )
        if deferred is not None:
            return tc.id, deferred, f"pendiente de confirmación · {tc.function.name}", ctx_hint, False
    tool_content, trace_label, denied = _execute_tool(
        tc.function.name, args, registry, db=db, run=run, session=session, agent=agent, db_lock=db_lock
    )
    return tc.id, tool_content, trace_label, ctx_hint, denied


def _release_db_during_wait(db: Session | None) -> None:
    """Suelta la conexión del pool antes de una espera de red larga (LLM).

    La sesión retiene la conexión mientras haya una transacción abierta, y una
    llamada al modelo puede tardar decenas de segundos con la conexión parada.
    Al terminar el commit, la conexión vuelve al pool y la siguiente consulta
    toma otra (o la misma).
    """
    if db is None:
        return
    try:
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()


def _iter_blocking_with_keepalives(
    fn: Callable[[], Any],
    *,
    message: str,
    interval: float = KEEPALIVE_INTERVAL_S,
) -> Iterator[tuple[str, Any]]:
    """Ejecuta `fn` en un hilo y emite keepalive mientras bloquea."""
    outcome: dict[str, Any] = {}

    def worker() -> None:
        try:
            outcome["value"] = fn()
        except Exception as exc:
            outcome["error"] = exc

    # El hilo hereda el contexto (empresa actual): threading no copia contextvars.
    thread = threading.Thread(target=contextvars.copy_context().run, args=(worker,), daemon=True)
    thread.start()
    while thread.is_alive():
        thread.join(timeout=interval)
        if thread.is_alive():
            yield ("keepalive", {"message": message})
    if "error" in outcome:
        raise outcome["error"]
    yield ("__result__", outcome["value"])


def _validate_agent_chat(agent: Agent | None) -> ChatTurnResult | None:
    if agent is None:
        return _error_result("Este chat no tiene un agente asociado.")
    if not settings.CHAT_LLM_ENABLED:
        return _error_result(
            "El motor conversacional está desactivado. Activa CHAT_LLM_ENABLED en la configuración del servidor.",
            detail="CHAT_LLM_ENABLED=false",
        )
    if not settings.azure_llm_configured or get_azure_openai_client() is None:
        if not settings.llm_is_azure:
            return _error_result(
                "El motor conversacional no está configurado. "
                "Revisa LLM_BASE_URL y LLM_MODEL en cwp/.env (Ollama local) y reinicia el backend.",
                detail="llm_local_missing",
            )
        has_key = bool((settings.AZURE_OPENAI_API_KEY or "").strip())
        if not has_key:
            return _error_result(
                "El motor conversacional no está configurado. "
                "Añade AZURE_OPENAI_API_KEY en cwp/.env y reinicia el backend (docker compose restart backend).",
                detail="azure_openai_api_key_missing",
            )
        return _error_result(
            "Azure OpenAI no está configurado. Revisa AZURE_OPENAI_ENDPOINT y AZURE_OPENAI_DEPLOYMENT.",
            detail="azure_openai_missing",
        )
    return None


@dataclass
class _ChatCtx:
    """Estado del bucle de rondas de un turno de chat.

    Solo vive dentro de ``iter_agent_chat_events``: agrupa lo que cada paso
    auxiliar necesita sin arrastrar una decena de parámetros. ``messages``,
    ``trace`` y ``tool_results`` se mutan en sitio durante el bucle.
    """

    db: Session
    agent: Agent
    user: User | None
    session: ConversationSession | None
    session_id: str | None
    correlation_id: str | None
    user_text: str
    registry: dict[str, Any]
    knowledge_access: Any
    internal_tool_names: Any
    restricted_tools: Any
    completion_kwargs: dict[str, Any]
    max_rounds: int
    max_tools_round: int
    messages: list[dict[str, Any]]
    trace: list[str] = field(default_factory=list)
    ui_blocks: list[dict[str, Any]] = field(default_factory=list)
    tool_results: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    lazy_catalog: list[dict[str, Any]] = field(default_factory=list)
    new_ctx: str | None = None
    new_search_ctx: dict[str, str] | None = None


def _prepare_chat_turn(
    db: Session,
    user_text: str,
    session_ctx: str | None,
    history: list[ConversationMessage] | None,
    agent: Agent | None,
    session_search_ctx: dict[str, str] | None,
    *,
    user: User | None,
    session_id: str | None,
    session: ConversationSession | None,
) -> Iterator[tuple[str, Any]]:
    """Valida el agente, resuelve sus tools (MCP + internas) y arma el historial.

    Emite ``status`` al entrar y, si algo no se puede preparar, ``result`` con
    el error. Devuelve el ``_ChatCtx`` listo para el bucle (o None si ya se
    emitió un resultado de error).
    """
    err = _validate_agent_chat(agent)
    if err:
        yield ("result", err)
        return None

    yield ("status", {"message": "Analizando tu consulta…"})

    loaded = _load_agent_with_grants(db, agent)  # type: ignore[arg-type]
    if not loaded:
        yield ("result", _error_result("No se pudo cargar la configuración del agente."))
        return None

    servers = _agent_servers(loaded)
    agent_tool_access = resolve_agent_tool_access(loaded)
    user_tool_access: UserToolAccess = resolve_user_tool_access(db, user)
    tools, registry, restricted_tools = build_openai_tools(
        servers,
        loaded,
        is_tool_allowed=_combined_tool_allowed(agent_tool_access, user_tool_access),
    )

    # Resolución perezosa: si el agente tiene demasiadas tools de conectores (o lo
    # pide con response_config.lazy_tools) no van al prompt — el modelo las descubre
    # con buscar_tools. El registry conserva todas las concedidas: la ejecución no
    # cambia, solo lo que ve el modelo.
    lazy_mode = _lazy_catalog_enabled(loaded, len(tools))
    lazy_catalog = tools if lazy_mode else []
    if lazy_mode:
        tools = []

    # Conocimiento: acceso efectivo = áreas del agente ∩ áreas del rol del usuario.
    knowledge_access = combine_knowledge_access(
        resolve_agent_knowledge_access(loaded),
        resolve_user_knowledge_access(db, user),
    )
    tools = tools + build_knowledge_tool_schemas(knowledge_access)

    # Orquestación: delegar en otros puestos y, dentro de un expediente, entregar resultados.
    from app.services.case_tools import (
        CASE_TOOL_NAMES,
        build_case_tool_schemas,
        case_prompt_section,
        current_step,
        orchestration_enabled,
    )

    case_step = current_step(db, str(session_id)) if session_id else None
    use_case_tools = case_step is not None or orchestration_enabled(loaded)
    if use_case_tools:
        tools = tools + build_case_tool_schemas(case_step is not None)
    internal_tool_names = KNOWLEDGE_TOOL_NAMES | (CASE_TOOL_NAMES if use_case_tools else frozenset())

    # CWP 3.2: mensajería entre agentes (bus supervisado) y avisos a personas.
    from app.services.bus_tools import (
        BUS_TOOL_NAMES,
        build_bus_tool_schemas,
        bus_prompt_section,
    )

    tools = tools + build_bus_tool_schemas(loaded)
    internal_tool_names = internal_tool_names | BUS_TOOL_NAMES

    # CWP10 · tickets: seguimiento de trabajo entre equipos (lectura + escritura gobernada).
    from app.services.ticket_tools import (
        TICKET_TOOL_NAMES,
        build_ticket_tool_schemas,
        ticket_prompt_section,
    )

    tools = tools + build_ticket_tool_schemas(loaded)
    internal_tool_names = internal_tool_names | TICKET_TOOL_NAMES

    # CWP Spider: herramientas internas de los digital workers de Transformación.
    from app.services.discovery import tools as spider_tools

    spider_schemas = spider_tools.tool_schemas(loaded)
    if spider_schemas:
        tools = tools + spider_schemas
        internal_tool_names = internal_tool_names | spider_tools.SPIDER_TOOL_NAMES

    # CWP10 · lienzo: artefactos que usuario y agente coeditan en la conversación.
    from app.services.workspace_tools import (
        WORKSPACE_TOOL_NAMES,
        build_workspace_tool_schemas,
        workspace_prompt_section,
    )

    if session is not None:
        tools = tools + build_workspace_tool_schemas()
        internal_tool_names = internal_tool_names | WORKSPACE_TOOL_NAMES

    if lazy_mode:
        tools = tools + [_BUSCAR_TOOLS_SCHEMA]
        internal_tool_names = internal_tool_names | {TOOL_DISCOVERY_NAME}

    new_ctx = session_ctx
    new_search_ctx = merge_search_ctx(session_search_ctx, infer_search_ctx_from_user_text(user_text))

    session_files = []
    if session is not None:
        from app.services.conversation_file_service import list_conversation_files

        session_files = list_conversation_files(db, session)

    from app.services.llm.agent_limits import (
        chat_max_tokens,
        chat_max_tool_rounds,
        chat_max_tools_per_round,
        resolve_llm_deployment,
    )

    max_rounds = chat_max_tool_rounds(loaded)
    max_tools_round = chat_max_tools_per_round(loaded)
    llm_deployment = resolve_llm_deployment(loaded)
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": build_agent_system_prompt(
                loaded,
                session_ctx,
                new_search_ctx,
                restricted_tools=restricted_tools,
                knowledge_access=knowledge_access,
                session_files=session_files,
                max_tools_per_round=max_tools_round,
            ),
        },
        *_build_history(history or []),
        {"role": "user", "content": user_text},
    ]
    if spider_schemas:
        messages[0]["content"] += "\n\n" + spider_tools.prompt_section(loaded)
    try:
        messages[0]["content"] += "\n\n" + bus_prompt_section(db, loaded)
    except Exception as exc:  # noqa: BLE001 — sin bus, el agente trabaja igual
        logger.warning("Sin sección de mensajería para el prompt", extra_data={"error": str(exc)})
    try:
        ticket_sec = ticket_prompt_section(db, loaded)
        if ticket_sec:
            messages[0]["content"] += "\n\n" + ticket_sec
    except Exception as exc:  # noqa: BLE001 — sin tickets, el agente trabaja igual
        logger.warning("Sin sección de tickets para el prompt", extra_data={"error": str(exc)})
    if use_case_tools:
        try:
            messages[0]["content"] += "\n\n" + case_prompt_section(db, loaded, case_step)
        except Exception as exc:  # noqa: BLE001 — sin directorio, el agente trabaja igual
            logger.warning("Sin directorio de puestos para el prompt", extra_data={"error": str(exc)})
    if lazy_mode:
        messages[0]["content"] += "\n\n" + _lazy_prompt_section(len(lazy_catalog))
    if session is not None:
        messages[0]["content"] += "\n\n" + workspace_prompt_section()
        try:
            from app.services.sala_service import sala_prompt_section

            sala_sec = sala_prompt_section(db, session)
            if sala_sec:
                messages[0]["content"] += "\n\n" + sala_sec
        except Exception as exc:  # noqa: BLE001 — sin sala, el chat funciona igual
            logger.info("Sin sección de sala para el prompt", extra_data={"error": str(exc)})

    completion_kwargs: dict[str, Any] = {
        "temperature": 0.2,
        "max_tokens": chat_max_tokens(loaded),
        "deployment": llm_deployment,
    }
    if tools:
        completion_kwargs["tools"] = tools

    return _ChatCtx(
        db=db,
        agent=loaded,
        user=user,
        session=session,
        session_id=session_id,
        correlation_id=None,
        user_text=user_text,
        registry=registry,
        knowledge_access=knowledge_access,
        internal_tool_names=internal_tool_names,
        restricted_tools=restricted_tools,
        completion_kwargs=completion_kwargs,
        max_rounds=max_rounds,
        max_tools_round=max_tools_round,
        messages=messages,
        lazy_catalog=lazy_catalog,
        new_ctx=new_ctx,
        new_search_ctx=new_search_ctx,
    )


def _iter_chat_llm(ctx: _ChatCtx, round_idx: int) -> Iterator[tuple[str, Any]]:
    """Una llamada al modelo con keepalives SSE. Devuelve la respuesta."""
    yield (
        "llm_start",
        {"round": round_idx + 1, "message": "Razonando y decidiendo qué fuentes consultar…"},
    )
    _release_db_during_wait(ctx.db)
    response = None
    for kind, payload in _iter_blocking_with_keepalives(
        lambda: _chat_completion_with_retry(
            ctx.messages,
            usage_ctx=LlmUsageContext(
                db=ctx.db,
                surface=LLM_SURFACE_CHAT,
                agent_id=str(ctx.agent.id) if ctx.agent.id else None,
                user_id=str(ctx.user.id) if ctx.user is not None else None,
                conversation_id=str(ctx.session_id) if ctx.session_id else None,
                deployment=ctx.completion_kwargs.get("deployment"),
            ),
            **ctx.completion_kwargs,
        ),
        message="Esperando respuesta del modelo…",
    ):
        if kind == "__result__":
            response = payload
        else:
            yield kind, payload
    assert response is not None
    return response


def _chat_tool_start_event(ctx: _ChatCtx, tool_name: str) -> tuple[str, Any]:
    server = ctx.registry.get(tool_name)
    return (
        "tool_start",
        {
            "tool": tool_name,
            "server": server.slug if server else "conocimiento"
            if tool_name in KNOWLEDGE_TOOL_NAMES
            else "expediente" if tool_name in ctx.internal_tool_names
            else None,
            "label": tool_progress_label(tool_name),
        },
    )


# CWP 6.0 · resolución perezosa de tools de conectores (lazy tool catalog):
# con muchas tools concedidas el agente no recibe los schemas en el prompt;
# los descubre con la tool interna buscar_tools y luego las llama por nombre.
TOOL_DISCOVERY_NAME = "buscar_tools"
LAZY_TOOLS_THRESHOLD = 60

_BUSCAR_TOOLS_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": TOOL_DISCOVERY_NAME,
        "description": (
            "Descubre las tools de los conectores concedidas al agente. Devuelve los schemas "
            "completos de las más relevantes para poder llamarlas por su nombre en el siguiente paso."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "consulta": {
                    "type": "string",
                    "description": (
                        "Qué necesitas hacer: la acción, el dato o el conector "
                        "(ej. «enviar email», «vídeo de YouTube», «facturas», «wordpress»)."
                    ),
                },
                "limite": {
                    "type": "integer",
                    "description": "Máximo de tools a devolver (1-15; por defecto 8).",
                },
            },
            "required": ["consulta"],
        },
    },
}


def _lazy_catalog_enabled(agent: Agent | None, schema_count: int) -> bool:
    flag = (agent.response_config or {}).get("lazy_tools") if agent else None
    return bool(flag) if flag is not None else schema_count > LAZY_TOOLS_THRESHOLD


def _lazy_prompt_section(catalog_size: int) -> str:
    return (
        f"Tienes acceso a las tools de tus conectores ({catalog_size} disponibles), pero sus "
        f"schemas no vienen precargados. Cuando necesites una fuente externa, usa primero "
        f"«{TOOL_DISCOVERY_NAME}» describiendo lo que quieres hacer y luego llama a la tool "
        "devuelta por su nombre."
    )


def _search_lazy_catalog(ctx: _ChatCtx, args: dict[str, Any]) -> str:
    tokens = [t for t in re.split(r"[^\w]+", str(args.get("consulta") or "").lower()) if len(t) >= 3]
    limit = max(1, min(int(args.get("limite") or 8), 15))
    scored: list[tuple[int, dict[str, Any]]] = []
    for schema in ctx.lazy_catalog:
        fn = schema.get("function") or {}
        name = str(fn.get("name") or "")
        haystack = f"{name} {fn.get('description') or ''}".lower()
        score = sum(3 if t in name.lower() else 1 for t in tokens if t in haystack)
        if score:
            scored.append((score, schema))
    scored.sort(key=lambda item: -item[0])
    hits = [schema for _, schema in scored[:limit]]
    if not hits:
        return json.dumps(
            {
                "ok": False,
                "error": "Ninguna tool coincide; prueba con el nombre del conector o del dato.",
                "tools_disponibles": len(ctx.lazy_catalog),
            },
            ensure_ascii=False,
        )
    return json.dumps(
        {"ok": True, "tools": hits, "nota": "Ya puedes llamar a estas tools por su nombre."},
        ensure_ascii=False,
    )


def _take_ui_block(ctx: _ChatCtx, tool_content: str) -> str:
    """Pantallas A2UI: el bloque va al mensaje del agente; al modelo solo le llega el resumen."""
    from app.services.workspace_tools import UI_BLOCK_KEY

    try:
        parsed = json.loads(tool_content)
    except (TypeError, json.JSONDecodeError):
        return tool_content
    if not isinstance(parsed, dict) or UI_BLOCK_KEY not in parsed:
        return tool_content
    ctx.ui_blocks.append(parsed.pop(UI_BLOCK_KEY))
    return json.dumps(parsed, ensure_ascii=False)


def _run_internal_tool_call(ctx: _ChatCtx, tc: Any) -> tuple[str, Any]:
    """Ejecuta una tool interna (conocimiento, bus, expediente, spider) en este hilo
    y devuelve el evento ``tool_done`` listo para emitir."""
    from app.services.bus_tools import BUS_TOOL_NAMES, execute_bus_tool
    from app.services.case_tools import CASE_TOOL_NAMES, execute_case_tool
    from app.services.discovery import tools as spider_tools
    from app.services.ticket_tools import TICKET_TOOL_NAMES, execute_ticket_tool
    from app.services.workspace_tools import WORKSPACE_TOOL_NAMES, execute_workspace_tool

    tool_name = tc.function.name
    try:
        args = json.loads(tc.function.arguments or "{}")
    except json.JSONDecodeError:
        args = {}
    if tool_name == TOOL_DISCOVERY_NAME:
        tool_content = _search_lazy_catalog(ctx, args)
    elif tool_name in spider_tools.SPIDER_TOOL_NAMES:
        tool_content = spider_tools.execute(
            ctx.db, tool_name, args, agent=ctx.agent, user=ctx.user,
            session_id=str(ctx.session_id) if ctx.session_id else None,
        )
    elif tool_name in BUS_TOOL_NAMES:
        tool_content = execute_bus_tool(
            ctx.db, tool_name, args, agent=ctx.agent, user=ctx.user,
            session_id=str(ctx.session_id) if ctx.session_id else None,
        )
    elif tool_name in TICKET_TOOL_NAMES:
        tool_content = execute_ticket_tool(
            ctx.db, tool_name, args, agent=ctx.agent, user=ctx.user,
            session_id=str(ctx.session_id) if ctx.session_id else None,
        )
    elif tool_name in WORKSPACE_TOOL_NAMES:
        tool_content = execute_workspace_tool(ctx.db, tool_name, args, session=ctx.session, agent=ctx.agent)
        tool_content = _take_ui_block(ctx, tool_content)
    elif tool_name in CASE_TOOL_NAMES:
        tool_content = execute_case_tool(
            ctx.db, tool_name, args, agent=ctx.agent, user=ctx.user,
            session_id=str(ctx.session_id) if ctx.session_id else None,
        )
    else:
        tool_content = execute_knowledge_tool(
            tool_name,
            args,
            ctx.knowledge_access,
            db=ctx.db,
            actor_label=ctx.agent.name,
            correlation_id=ctx.correlation_id,
            agent_id=ctx.agent.id,
            user_id=ctx.user.id if ctx.user is not None else None,
        )
    ok = True
    try:
        parsed = json.loads(tool_content)
        ok = bool(parsed.get("ok", True)) and "error" not in parsed
    except json.JSONDecodeError:
        ok = False
    trace_label = (
        f"catálogo · {tool_name}" if tool_name == TOOL_DISCOVERY_NAME
        else f"spider · {tool_name}" if tool_name in spider_tools.SPIDER_TOOL_NAMES
        else f"expediente · {tool_name}" if tool_name in CASE_TOOL_NAMES
        else f"mensajería · {tool_name}" if tool_name in BUS_TOOL_NAMES
        else f"tickets · {tool_name}" if tool_name in TICKET_TOOL_NAMES
        else f"lienzo · {tool_name}" if tool_name in WORKSPACE_TOOL_NAMES
        else f"conocimiento · {tool_name}"
    )
    ctx.trace.append(trace_label)
    ctx.messages.append(_tool_result_message(tc.id, tool_content))
    return ("tool_done", {"tool": tool_name, "trace": trace_label, "ok": ok})


def _iter_mcp_tool_calls(ctx: _ChatCtx, mcp_calls: list[Any]) -> Iterator[tuple[str, Any]]:
    """Tools MCP en paralelo con keepalives; deja traza, contexto y mensajes."""
    max_workers = min(6, len(mcp_calls))
    db_lock = threading.Lock()
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_map = {
            pool.submit(
                contextvars.copy_context().run,
                _run_tool_call,
                tc,
                ctx.registry,
                db=ctx.db,
                session=ctx.session,
                agent=ctx.agent,
                db_lock=db_lock,
                user=ctx.user,
            ): tc
            for tc in mcp_calls
        }
        pending = set(future_map.keys())
        while pending:
            done, pending = wait(
                pending,
                timeout=KEEPALIVE_INTERVAL_S,
                return_when=FIRST_COMPLETED,
            )
            if not done:
                yield ("keepalive", {"message": "Consultando fuentes de datos…"})
                continue
            for future in done:
                tc = future_map[future]
                tool_name = tc.function.name
                tc_id, tool_content, trace_label, ctx_hint, denied = future.result()
                ok = True
                try:
                    parsed = json.loads(tool_content)
                    ok = bool(parsed.get("ok", True)) and "error" not in parsed
                    if ok:
                        ctx.tool_results.append((tool_name, parsed))
                except json.JSONDecodeError:
                    ok = False
                    parsed = {}
                if denied and trace_label:
                    ctx.trace.append(trace_label)
                try:
                    tool_args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    tool_args = {}
                ctx_updates = search_ctx_from_tool_args(tool_name, tool_args)
                if ctx_updates:
                    ctx.new_search_ctx = merge_search_ctx(ctx.new_search_ctx, ctx_updates)
                if ctx_hint:
                    ctx.new_ctx = ctx_hint
                if trace_label:
                    ctx.trace.append(trace_label)
                if isinstance(parsed, dict) and parsed.get("pendiente_confirmacion"):
                    yield (
                        "action_pending",
                        {"action_id": parsed.get("id_accion"), "tool": tool_name, "risk_level": parsed.get("riesgo")},
                    )
                elif ok and isinstance(parsed, dict):
                    block = _mcp_app_block(ctx, tool_name, tool_args, parsed, db_lock=db_lock)
                    if block:
                        ctx.ui_blocks.append(block)
                        yield ("ui_resource", {k: v for k, v in block.items() if k != "tool_result"})
                yield (
                    "tool_done",
                    {
                        "tool": tool_name,
                        "trace": trace_label,
                        "ok": ok,
                    },
                )
                ctx.messages.append(_tool_result_message(tc_id, tool_content))


def _chat_final_result(ctx: _ChatCtx, final_text: str) -> ChatTurnResult:
    """Construye el resultado del turno cuando el modelo responde sin tools."""
    content_blocks = (
        (compose_content_blocks(ctx.agent, ctx.tool_results) or [])
        + file_blocks_from_tool_payloads(ctx.tool_results)
        + ctx.ui_blocks
    )
    show_trace = bool((ctx.agent.response_config or {}).get("show_trace_in_html", True))
    content_html = sanitize_html_pii(
        markdown_to_safe_html(final_text) + (trace_html(ctx.trace, False) if show_trace else "")
    )
    detail_parts: list[str] = []
    if ctx.new_ctx:
        detail_parts.append(ctx.new_ctx)
    if ctx.trace:
        detail_parts.append(", ".join(ctx.trace))
    elif not ctx.trace:
        detail_parts.append("sin tools")
    if ctx.restricted_tools:
        detail_parts.append(f"recortadas: {', '.join(sorted(ctx.restricted_tools))}")
    detail = " · ".join(detail_parts) if detail_parts else "—"
    serialized_search = serialize_search_ctx(ctx.new_search_ctx)
    return ChatTurnResult(
        content_html=content_html,
        trace=ctx.trace,
        content_blocks=content_blocks,
        asset_ctx=ctx.new_ctx,
        search_ctx=serialized_search,
        audit_action="consulta · Azure OpenAI + MCP",
        audit_detail=detail[:500],
        audit_result="OK",
    )


def _chat_limit_result(ctx: _ChatCtx) -> ChatTurnResult:
    """Resultado cuando se agota el límite de rondas de tools."""
    return ChatTurnResult(
        content_html=markdown_to_safe_html(
            "He alcanzado el límite de consultas internas. Prueba una pregunta más concreta."
        )
        + trace_html(ctx.trace, False),
        trace=ctx.trace,
        content_blocks=(compose_content_blocks(ctx.agent, ctx.tool_results) or [])
        + file_blocks_from_tool_payloads(ctx.tool_results),
        asset_ctx=ctx.new_ctx,
        search_ctx=serialize_search_ctx(ctx.new_search_ctx),
        audit_action="consulta · límite tools",
        audit_detail=", ".join(ctx.trace),
        audit_result="OK",
    )


def iter_agent_chat_events(
    db: Session,
    user_text: str,
    session_ctx: str | None,
    history: list[ConversationMessage] | None,
    agent: Agent | None,
    session_search_ctx: dict[str, str] | None = None,
    *,
    user: User | None = None,
    correlation_id: str | None = None,
    session_id: str | None = None,
    session: ConversationSession | None = None,
) -> Iterator[tuple[str, Any]]:
    """Generador de eventos de progreso + resultado final ('result', ChatTurnResult).

    Estructura: ``_prepare_chat_turn`` arma el turno → bucle de rondas (LLM →
    tools internas → tools MCP en paralelo) → ``_chat_final_result`` o
    ``_chat_limit_result``.
    """
    ctx = yield from _prepare_chat_turn(
        db, user_text, session_ctx, history, agent, session_search_ctx,
        user=user, session_id=session_id, session=session,
    )
    if ctx is None:
        return
    ctx.correlation_id = correlation_id

    try:
        for round_idx in range(ctx.max_rounds):
            response = yield from _iter_chat_llm(ctx, round_idx)
            choice = response.choices[0]
            msg = choice.message

            if msg.tool_calls:
                requested = list(msg.tool_calls)
                tool_calls, dropped = _cap_tool_calls(requested, ctx.max_tools_round)
                if dropped:
                    logger.warning(
                        "Turno de chat recortado: demasiadas tools en paralelo",
                        extra_data={
                            "requested": len(requested),
                            "kept": len(tool_calls),
                            "dropped": dropped,
                            "session_id": ctx.session_id,
                            "agent_slug": ctx.agent.slug,
                        },
                    )
                    yield (
                        "status",
                        {
                            "message": (
                                f"El modelo pidió {len(requested)} consultas a la vez; "
                                f"se ejecutan las {len(tool_calls)} primeras."
                            )
                        },
                    )
                planned = [tc.function.name for tc in tool_calls]
                yield ("tools_planned", {"tools": planned, "count": len(planned)})
                ctx.messages.append(_assistant_message_dump(msg, tool_calls=tool_calls))

                knowledge_calls = [
                    tc for tc in tool_calls if tc.function.name in ctx.internal_tool_names
                ]
                mcp_calls = [
                    tc for tc in tool_calls if tc.function.name not in ctx.internal_tool_names
                ]

                for tc in tool_calls:
                    yield _chat_tool_start_event(ctx, tc.function.name)

                # Tools de conocimiento: internas y rápidas (blob), se ejecutan en
                # el hilo principal porque la sesión de BD no es thread-safe.
                for tc in knowledge_calls:
                    yield _run_internal_tool_call(ctx, tc)

                if not mcp_calls:
                    continue

                yield from _iter_mcp_tool_calls(ctx, mcp_calls)
                continue

            final_text = (msg.content or "").strip()
            if not final_text:
                final_text = "No he podido generar una respuesta. ¿Puedes reformular la pregunta?"
            yield ("result", _chat_final_result(ctx, final_text))
            return

        yield ("result", _chat_limit_result(ctx))
    except Exception as exc:
        yield (
            "result",
            _classify_chat_error(
                exc,
                correlation_id=correlation_id,
                session_id=ctx.session_id,
                agent_slug=ctx.agent.slug if ctx.agent else None,
                user_preview=user_text,
                tools_trace=ctx.trace,
            ),
        )


def respond_agent_chat(
    db: Session,
    user_text: str,
    session_ctx: str | None,
    history: list[ConversationMessage] | None,
    agent: Agent | None,
    session_search_ctx: dict[str, str] | None = None,
    *,
    user: User | None = None,
    correlation_id: str | None = None,
    session_id: str | None = None,
    session: ConversationSession | None = None,
) -> ChatTurnResult:
    result: ChatTurnResult | None = None
    for kind, payload in iter_agent_chat_events(
        db,
        user_text,
        session_ctx,
        history,
        agent,
        session_search_ctx=session_search_ctx,
        user=user,
        correlation_id=correlation_id,
        session_id=session_id,
        session=session,
    ):
        if kind == "result":
            result = payload
    assert result is not None
    return result
