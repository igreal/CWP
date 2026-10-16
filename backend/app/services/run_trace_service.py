"""Trazabilidad de depuración de un ciclo (solo administradores).

Fuente de verdad: JSON incremental en blob (`runs/{run_id}/trace.json`).
El TXT se genera al descargar, enriquecido con ficheros y auditoría actuales.

Las escrituras nunca rompen el ciclo: un fallo de blob se registra y se sigue.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Callable
from urllib.parse import quote

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.agent_run import AgentRun, RunFile
from app.models.audit_event import AuditEvent
from app.models.user import User
from app.services.mcp_artifacts import HIDDEN_ARG_KEYS
from app.services.run_file_service import list_run_files
from app.services.run_file_storage import RunFileStorageError, get_run_file_storage

logger = get_logger(__name__)

TRACE_VERSION = 1
TRACE_RESULT_MAX_CHARS = 200_000
TRACE_JSON_NAME = "trace.json"


class TraceNotFoundError(Exception):
    """El ciclo aún no tiene traza persistida."""


def trace_storage_ref(run_id: str) -> str:
    return f"runs/{run_id}/{TRACE_JSON_NAME}"


def has_run_trace(run: AgentRun) -> bool:
    try:
        get_run_file_storage().load(trace_storage_ref(str(run.id)))
        return True
    except RunFileStorageError:
        return False


def load_trace(run: AgentRun) -> dict[str, Any] | None:
    try:
        raw = get_run_file_storage().load(trace_storage_ref(str(run.id)))
    except RunFileStorageError:
        return None
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError):
        return None
    return parsed if isinstance(parsed, dict) else None


def init_run_trace(db: Session, run: AgentRun, agent: Agent, user: User | None = None) -> None:
    """Snapshot inmutable al lanzar. Si el blob falla, el ciclo continúa."""
    try:
        loaded = _load_agent(db, agent) or agent
        data = _empty_trace(run, loaded, user)
        data["snapshot"] = _agent_snapshot(loaded)
        _save_trace(run, data)
    except Exception as exc:
        logger.warning("No se pudo inicializar la traza del ciclo %s: %s", run.id, exc)


def record_advance_start(
    run: AgentRun,
    *,
    event: dict[str, Any],
    system_prompt: str,
    tools: list[dict[str, Any]] | None,
) -> None:
    def mut(data: dict[str, Any]) -> None:
        advances = data.setdefault("advances", [])
        advances.append(
            {
                "seq": len(advances) + 1,
                "at": _now(),
                "event": _jsonable(event),
                "system_prompt": system_prompt or "",
                "tools_offered": _tools_summary(tools),
                "rounds": [],
            }
        )

    _mutate_trace(run, mut)


def record_llm_round(
    run: AgentRun,
    response: Any,
    msg: Any,
    *,
    latency_ms: int,
    model: str | None = None,
) -> None:
    def mut(data: dict[str, Any]) -> None:
        advance = _current_advance(data)
        tool_calls = []
        for tc in getattr(msg, "tool_calls", None) or []:
            fn = getattr(tc, "function", None)
            raw_args = getattr(fn, "arguments", "") if fn is not None else ""
            tool_calls.append(
                {
                    "id": getattr(tc, "id", None),
                    "name": getattr(fn, "name", None) if fn is not None else None,
                    "arguments": _parse_args(raw_args),
                }
            )
        chosen = (model or "").strip() or (settings.AZURE_OPENAI_DEPLOYMENT or "").strip() or None
        advance.setdefault("rounds", []).append(
            {
                "turn": int(getattr(run, "turns_used", 0) or 0),
                "at": _now(),
                "latency_ms": latency_ms,
                "model": chosen,
                "usage": _usage_from_response(response),
                "assistant": {
                    "content": (getattr(msg, "content", None) or "") or None,
                    "tool_calls": tool_calls,
                },
                "tools": [],
            }
        )

    _mutate_trace(run, mut)


def record_tool_io(
    run: AgentRun,
    *,
    name: str,
    args: dict[str, Any] | None,
    result: str,
    duration_ms: int = 0,
    paso: int | None = None,
    error: str | None = None,
) -> None:
    clipped, truncated = _clip_text(result)

    def mut(data: dict[str, Any]) -> None:
        round_ = _current_round(data)
        entry: dict[str, Any] = {
            "name": name,
            "args": _sanitize_args(args),
            "result": _maybe_json(clipped),
            "result_truncated": truncated,
            "duration_ms": duration_ms,
        }
        if paso is not None:
            entry["paso"] = paso
        if error:
            entry["error"] = error
        if truncated and paso is not None:
            entry["result_full_ref"] = f"runs/{run.id}/pasos/{paso}.json"
        round_.setdefault("tools", []).append(entry)

    _mutate_trace(run, mut)


def record_human_event(run: AgentRun, kind: str, **payload: Any) -> None:
    def mut(data: dict[str, Any]) -> None:
        data.setdefault("human_events", []).append(
            {"kind": kind, "at": _now(), **_jsonable(payload)}
        )

    _mutate_trace(run, mut)


def record_error(run: AgentRun, reason: str, *, kind: str = "error") -> None:
    def mut(data: dict[str, Any]) -> None:
        data.setdefault("errors", []).append(
            {"kind": kind, "at": _now(), "reason": reason}
        )

    _mutate_trace(run, mut)


def record_advance_end(run: AgentRun) -> None:
    def mut(data: dict[str, Any]) -> None:
        advance = data.get("advances") or []
        if advance:
            advance[-1]["context_after"] = _jsonable(run.context or {})
            advance[-1]["status_after"] = run.status

    _mutate_trace(run, mut)


def render_run_trace_txt(db: Session, run: AgentRun) -> str:
    data = load_trace(run)
    if data is None:
        raise TraceNotFoundError("Aún no hay trazabilidad de este ciclo")
    files = list_run_files(db, run)
    audits = (
        db.query(AuditEvent)
        .filter(AuditEvent.correlation_id == run.correlation_id)
        .order_by(AuditEvent.created_at.asc())
        .all()
    )
    return _render_txt(data, run, files, audits)


def trace_download_filename(run: AgentRun) -> str:
    corr = (run.correlation_id or str(run.id)).replace("/", "-")
    return f"trazabilidad-{corr}.txt"


def trace_content_disposition(filename: str) -> str:
    ascii_name = filename.encode("ascii", "replace").decode("ascii").replace('"', "")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


# ---------------------------------------------------------------------------
# Persistencia
# ---------------------------------------------------------------------------

def _save_trace(run: AgentRun, data: dict[str, Any]) -> None:
    _touch_header(data, run)
    payload = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
    get_run_file_storage().save(trace_storage_ref(str(run.id)), payload)


def _mutate_trace(run: AgentRun, mutator: Callable[[dict[str, Any]], None]) -> None:
    if not getattr(run, "id", None):
        return
    try:
        data = load_trace(run)
        if data is None:
            data = _empty_trace(run, getattr(run, "agent", None), None)
        mutator(data)
        _save_trace(run, data)
    except Exception as exc:
        logger.warning("No se pudo actualizar la traza del ciclo %s: %s", run.id, exc)


def _empty_trace(run: AgentRun, agent: Agent | None, user: User | None) -> dict[str, Any]:
    return {
        "version": TRACE_VERSION,
        "run": _run_header(run, agent, user),
        "snapshot": {},
        "advances": [],
        "human_events": [],
        "errors": [],
    }


def _run_header(run: AgentRun, agent: Agent | None = None, user: User | None = None) -> dict[str, Any]:
    agent = agent or getattr(run, "agent", None)
    return {
        "id": str(run.id),
        "correlation_id": run.correlation_id,
        "agent_id": str(run.agent_id) if run.agent_id else None,
        "agent_name": getattr(agent, "name", None),
        "agent_slug": getattr(agent, "slug", None),
        "status": run.status,
        "dry_run": bool(run.dry_run),
        "turns_used": run.turns_used,
        "max_turns": run.max_turns,
        "created_by": str(run.created_by) if run.created_by else None,
        "created_by_label": _user_label(user),
        "created_at": _iso(run.created_at),
        "updated_at": _iso(run.updated_at),
        "finished_at": _iso(run.finished_at),
        "last_error": run.last_error,
        "summary": run.summary,
    }


def _touch_header(data: dict[str, Any], run: AgentRun) -> None:
    header = data.setdefault("run", {})
    header.update(
        {
            "status": run.status,
            "turns_used": run.turns_used,
            "max_turns": run.max_turns,
            "updated_at": _iso(run.updated_at),
            "finished_at": _iso(run.finished_at),
            "last_error": run.last_error,
            "summary": run.summary,
            "dry_run": bool(run.dry_run),
        }
    )


def _agent_snapshot(agent: Agent) -> dict[str, Any]:
    from app.services.knowledge_access import resolve_agent_knowledge_access
    from app.services.knowledge_tools import knowledge_prompt_section
    from app.services.platform_catalog_service import filter_runtime_skills

    skills = filter_runtime_skills(getattr(agent, "skills", None) or [])
    knowledge = resolve_agent_knowledge_access(agent)
    from app.services.llm.agent_limits import resolve_llm_deployment

    return {
        "mission": agent.mission,
        "llm_deployment": getattr(agent, "llm_deployment", None),
        "llm_deployment_resolved": resolve_llm_deployment(agent),
        "reglas": agent.reglas or [],
        "skills": [
            {
                "slug": s.slug,
                "name": s.name,
                "version": s.version,
                "summary": s.summary,
                "description": s.description,
                "flujo": s.flujo,
                "reglas": s.reglas,
                "done_when": s.done_when,
                "required_tools": s.required_tools,
                "guardrails": s.guardrails,
            }
            for s in skills
        ],
        "checkpoint_config": agent.checkpoint_config,
        "mcp_grants": [
            {
                "server_id": str(g.mcp_server_id),
                "access_level": g.access_level,
            }
            for g in (getattr(agent, "mcp_grants", None) or [])
        ],
        "knowledge_areas": [
            {
                "slug": a.slug,
                "name": a.name,
                "path_prefix": a.path_prefix,
                "level": a.level,
            }
            for a in knowledge.areas.values()
        ],
        "knowledge_index": knowledge_prompt_section(knowledge) or None,
    }


def _load_agent(db: Session, agent: Agent) -> Agent | None:
    from app.services.agent_chat_engine import _load_agent_with_grants

    return _load_agent_with_grants(db, agent)


# ---------------------------------------------------------------------------
# Render TXT
# ---------------------------------------------------------------------------

def _render_txt(
    data: dict[str, Any],
    run: AgentRun,
    files: list[RunFile],
    audits: list[AuditEvent],
) -> str:
    header = {**(data.get("run") or {}), **_run_header(run)}
    snapshot = data.get("snapshot") or {}
    parts: list[str] = [
        "=" * 72,
        "Kiril · TRAZABILIDAD DE CICLO",
        "=" * 72,
        _kv("run_id", header.get("id")),
        _kv("correlation_id", header.get("correlation_id")),
        _kv("agente", f"{header.get('agent_name') or '—'} ({header.get('agent_slug') or '—'})"),
        _kv("estado", header.get("status")),
        _kv("dry_run", header.get("dry_run")),
        _kv("turnos", f"{header.get('turns_used')}/{header.get('max_turns')}"),
        _kv("creado_por", header.get("created_by_label") or header.get("created_by")),
        _kv("created_at", header.get("created_at")),
        _kv("finished_at", header.get("finished_at")),
        _kv("last_error", header.get("last_error") or "—"),
        _kv(
            "modelo",
            snapshot.get("llm_deployment_resolved")
            or snapshot.get("llm_deployment")
            or settings.AZURE_OPENAI_DEPLOYMENT
            or "—",
        ),
        "",
        _section("1. SNAPSHOT DEL AGENTE (al lanzar)"),
        _kv("misión", snapshot.get("mission") or "—"),
        "",
        "Reglas:",
        _dump(snapshot.get("reglas") or []),
        "",
        "Skills:",
        _dump(snapshot.get("skills") or []),
        "",
        "checkpoint_config:",
        _dump(snapshot.get("checkpoint_config") or {}),
        "",
        "Grants MCP:",
        _dump(snapshot.get("mcp_grants") or []),
        "",
        "Áreas de knowledge:",
        _dump(snapshot.get("knowledge_areas") or []),
        "",
        "Índice de knowledge (lo que ve el prompt):",
        str(snapshot.get("knowledge_index") or "(sin áreas concedidas)"),
    ]

    advances = data.get("advances") or []
    if not advances:
        parts += ["", _section("2–4. SIN AVANCES LLM"), "(el ciclo se lanzó pero aún no hay rondas)"]

    for adv in advances:
        seq = adv.get("seq")
        parts += [
            "",
            _section(f"AVANCE {seq} · evento {((adv.get('event') or {}).get('type') or '?')} · {adv.get('at')}"),
            "Evento:",
            _dump(adv.get("event") or {}),
            "",
            f"--- SYSTEM PROMPT (avance {seq}) ---",
            str(adv.get("system_prompt") or "(vacío)"),
            "",
            "Tools ofrecidas:",
            _dump(adv.get("tools_offered") or []),
        ]
        for rnd in adv.get("rounds") or []:
            parts += [
                "",
                f"--- RONDA LLM · turno {rnd.get('turn')} · {rnd.get('latency_ms')} ms · {rnd.get('at')} ---",
                _kv("modelo", rnd.get("model")),
                "usage:",
                _dump(rnd.get("usage") or {}),
                "",
                "Assistant:",
                _dump(rnd.get("assistant") or {}),
            ]
            for tool in rnd.get("tools") or []:
                parts += [
                    "",
                    f"Tool «{tool.get('name')}»"
                    + (f" · paso {tool.get('paso')}" if tool.get("paso") is not None else "")
                    + (f" · {tool.get('duration_ms')} ms" if tool.get("duration_ms") is not None else ""),
                    "args:",
                    _dump(tool.get("args") or {}),
                    "result"
                    + (" (truncado)" if tool.get("result_truncated") else "")
                    + ":",
                    _dump(tool.get("result")),
                ]
                if tool.get("error"):
                    parts.append(_kv("error", tool.get("error")))
                if tool.get("result_full_ref"):
                    parts.append(_kv("result_full_ref", tool.get("result_full_ref")))
        if adv.get("context_after") is not None:
            parts += ["", f"Contexto al cerrar el avance {seq}:", _dump(adv.get("context_after"))]
        if adv.get("status_after"):
            parts.append(_kv("status_after", adv.get("status_after")))

    parts += ["", _section("5. EVENTOS HUMANOS")]
    human = data.get("human_events") or []
    parts.append(_dump(human) if human else "(ninguno)")

    parts += ["", _section("6. CONTEXTO ACTUAL"), _dump(run.context or {})]

    parts += ["", _section("7. FICHEROS DEL CICLO (metadatos)")]
    if files:
        parts.append(
            _dump(
                [
                    {
                        "file_id": rf.id,
                        "filename": rf.filename,
                        "kind": rf.kind,
                        "origin": rf.origin,
                        "source_path": rf.source_path,
                        "sha256": rf.sha256,
                        "size_bytes": rf.size_bytes,
                        "step_seq": rf.step_seq,
                        "content_type": rf.content_type,
                    }
                    for rf in files
                ]
            )
        )
    else:
        parts.append("(ninguno)")

    parts += ["", _section("8. ERRORES Y ESCALADOS")]
    errors = data.get("errors") or []
    if run.last_error and not any(e.get("reason") == run.last_error for e in errors):
        errors = [*errors, {"kind": "last_error", "reason": run.last_error}]
    parts.append(_dump(errors) if errors else "(ninguno)")

    parts += ["", _section("9. AUDITORÍA (mismo correlation_id)")]
    if audits:
        parts.append(
            _dump(
                [
                    {
                        "at": _iso(ev.created_at),
                        "actor": ev.actor_label,
                        "action": ev.action,
                        "detail": ev.detail,
                        "result": ev.result,
                    }
                    for ev in audits
                ]
            )
        )
    else:
        parts.append("(ninguno)")

    parts += ["", "=" * 72, "FIN DE TRAZABILIDAD", "=" * 72, ""]
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _current_advance(data: dict[str, Any]) -> dict[str, Any]:
    advances = data.setdefault("advances", [])
    if not advances:
        advances.append(
            {
                "seq": 1,
                "at": _now(),
                "event": {},
                "system_prompt": "",
                "tools_offered": [],
                "rounds": [],
            }
        )
    return advances[-1]


def _current_round(data: dict[str, Any]) -> dict[str, Any]:
    advance = _current_advance(data)
    rounds = advance.setdefault("rounds", [])
    if not rounds:
        rounds.append({"turn": 0, "at": _now(), "assistant": {}, "tools": []})
    return rounds[-1]


def _tools_summary(tools: list[dict[str, Any]] | None) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for item in tools or []:
        fn = item.get("function") if isinstance(item.get("function"), dict) else item
        name = fn.get("name") if isinstance(fn, dict) else None
        if not name:
            continue
        desc = (fn.get("description") or "") if isinstance(fn, dict) else ""
        out.append({"name": str(name), "description": str(desc)[:400]})
    return out


def _usage_from_response(response: Any) -> dict[str, Any] | None:
    if getattr(response, "usage", None) is None:
        return None
    from app.services.llm.llm_usage_service import extract_usage

    return extract_usage(response)


def _parse_args(raw: Any) -> Any:
    if isinstance(raw, dict):
        return _sanitize_args(raw)
    text = raw if isinstance(raw, str) else str(raw or "")
    if not text.strip():
        return {}
    try:
        parsed = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return text
    return _sanitize_args(parsed) if isinstance(parsed, dict) else parsed


def _sanitize_args(args: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(args, dict):
        return {}
    out: dict[str, Any] = {}
    for key, value in args.items():
        if key in HIDDEN_ARG_KEYS:
            out[key] = "<omitido>"
        else:
            out[key] = _jsonable(value)
    return out


def _clip_text(value: str, max_chars: int = TRACE_RESULT_MAX_CHARS) -> tuple[str, bool]:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    if len(text) <= max_chars:
        return text, False
    return (
        text[:max_chars] + f"\n… [truncado · {len(text)} chars; el JSON completo está en pasos/N.json]",
        True,
    )


def _maybe_json(text: str) -> Any:
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return text


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return str(value)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


def _now() -> str:
    return datetime.utcnow().isoformat()


def _user_label(user: User | None) -> str | None:
    if user is None:
        return None
    name = " ".join(p for p in (user.first_name, user.last_name) if p).strip()
    return name or user.email


def _section(title: str) -> str:
    return f"\n{'-' * 72}\n{title}\n{'-' * 72}"


def _kv(key: str, value: Any) -> str:
    return f"{key}: {value}"


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)
