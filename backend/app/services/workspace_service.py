"""Agent Workspace (CWP10): artefactos vivos, pantallas MCP Apps y puente UI→tools con confirmación.

El motor no sabe de ningún dominio: las pantallas (``ui://``) las publica cada MCP en
``_meta.ui.resourceUri`` y las tools que invocan pasan por la misma concesión
(agente ∩ rol del usuario) y la misma clasificación de gobierno que el chat.

Regla de escritura: toda tool ``write``/``external`` pedida desde una pantalla o por el agente
en el chat crea una ``WorkspaceAction`` pendiente. Solo se ejecuta cuando el usuario la
confirma; la decisión y el resultado quedan auditados.
"""
from __future__ import annotations

import json
import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.core.mcp_governance import (
    GOVERNANCE_EXTERNAL,
    GOVERNANCE_READ,
    GOVERNANCE_WRITE,
    is_offered_to_model,
    normalize_governance,
)
from app.models.conversation import ConversationMessage, ConversationSession
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.user import User
from app.models.workspace import (
    ACTION_EXECUTED,
    ACTION_FAILED,
    ACTION_PENDING,
    ACTION_REJECTED,
    ARTIFACT_KINDS,
    WorkspaceAction,
    WorkspaceArtifact,
    WorkspaceArtifactVersion,
)

logger = get_logger(__name__)

ACTOR_AGENT = "agent"
MAX_ARTIFACT_CHARS = 2_000_000
MAX_STORED_RESULT_CHARS = 200_000
RISK_LOW, RISK_MEDIUM, RISK_HIGH, RISK_CRITICAL = "bajo", "medio", "alto", "critico"
WRITE_GOVERNANCE = (GOVERNANCE_WRITE, GOVERNANCE_EXTERNAL)


class WorkspaceError(Exception):
    """Error de negocio con código HTTP sugerido."""

    def __init__(self, message: str, status_code: int = 400, payload: dict[str, Any] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}


def user_actor(user: User | None) -> str:
    return f"user:{user.id}" if user is not None else ACTOR_AGENT


# ─────────────────────────── artefactos ───────────────────────────


def artifact_out(a: WorkspaceArtifact, *, with_content: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": str(a.id),
        "session_id": str(a.session_id),
        "kind": a.kind,
        "title": a.title,
        "version": a.version,
        "file_id": str(a.file_id) if a.file_id else None,
        "created_by": a.created_by,
        "updated_by": a.updated_by,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "updated_at": a.updated_at.isoformat() if a.updated_at else None,
    }
    if with_content:
        out["content"] = a.content or ""
    return out


def list_artifacts(db: Session, session: ConversationSession) -> list[WorkspaceArtifact]:
    return (
        db.query(WorkspaceArtifact)
        .filter(WorkspaceArtifact.session_id == session.id)
        .order_by(WorkspaceArtifact.created_at)
        .all()
    )


def get_artifact(db: Session, session: ConversationSession, artifact_id: str) -> WorkspaceArtifact:
    try:
        aid = uuid.UUID(str(artifact_id))
    except (ValueError, TypeError):
        raise WorkspaceError("Artefacto no encontrado", 404) from None
    a = (
        db.query(WorkspaceArtifact)
        .filter(WorkspaceArtifact.id == aid, WorkspaceArtifact.session_id == session.id)
        .first()
    )
    if a is None:
        raise WorkspaceError("Artefacto no encontrado", 404)
    return a


def _check_content(content: str) -> str:
    content = content or ""
    if len(content) > MAX_ARTIFACT_CHARS:
        raise WorkspaceError(f"El artefacto supera {MAX_ARTIFACT_CHARS} caracteres", 413)
    return content


def create_artifact(
    db: Session, session: ConversationSession, *, title: str, kind: str = "markdown", content: str = "", author: str
) -> WorkspaceArtifact:
    title = (title or "").strip()[:200]
    if not title:
        raise WorkspaceError("El artefacto necesita un título")
    if kind not in ARTIFACT_KINDS:
        raise WorkspaceError(f"Tipo no soportado: {kind}. Usa {', '.join(ARTIFACT_KINDS)}")
    content = _check_content(content)
    a = WorkspaceArtifact(
        session_id=session.id, kind=kind, title=title, content=content, version=1, created_by=author, updated_by=author
    )
    db.add(a)
    db.flush()
    db.add(WorkspaceArtifactVersion(artifact_id=a.id, version=1, content=content, author=author))
    return a


def update_artifact(
    db: Session,
    session: ConversationSession,
    artifact_id: str,
    *,
    content: str | None = None,
    base_version: int | None,
    author: str,
    title: str | None = None,
) -> WorkspaceArtifact:
    """Concurrencia optimista: si ``base_version`` no es la vigente, 409 con la versión actual."""
    a = get_artifact(db, session, artifact_id)
    if base_version is not None and int(base_version) != a.version:
        raise WorkspaceError(
            "El artefacto ha cambiado mientras editabas",
            409,
            {"artifact": artifact_out(a)},
        )
    if title is not None and title.strip():
        a.title = title.strip()[:200]
    if content is None:
        a.updated_by = author
        a.updated_at = datetime.utcnow()
        return a
    content = _check_content(content)
    if content == (a.content or "") and title is None:
        return a
    a.content = content
    a.version += 1
    a.updated_by = author
    a.updated_at = datetime.utcnow()
    db.add(WorkspaceArtifactVersion(artifact_id=a.id, version=a.version, content=content, author=author))
    return a


def delete_artifact(db: Session, session: ConversationSession, artifact_id: str, user: User | None = None) -> None:
    """Borra el artefacto, su historial de versiones y, si ya nadie lo referencia,
    el ConversationFile + blob asociados (p. ej. binarios Office)."""
    a = get_artifact(db, session, artifact_id)
    title = a.title
    file_id = a.file_id
    db.delete(a)
    db.flush()
    if file_id:
        still_used = db.query(WorkspaceArtifact).filter(WorkspaceArtifact.file_id == file_id).count()
        still_used += db.query(WorkspaceArtifactVersion).filter(WorkspaceArtifactVersion.file_id == file_id).count()
        if not still_used:
            from app.models.conversation_file import ConversationFile
            from app.services.run_file_storage import RunFileStorageError, get_run_file_storage

            cf = db.get(ConversationFile, file_id)
            if cf is not None:
                if cf.storage_ref:
                    try:
                        get_run_file_storage().delete(cf.storage_ref)
                    except (RunFileStorageError, OSError):
                        pass
                db.delete(cf)
    _audit(db, session, user, "artifact_delete", f"artefacto '{title}' ({artifact_id})")


def list_versions(db: Session, session: ConversationSession, artifact_id: str) -> list[dict[str, Any]]:
    a = get_artifact(db, session, artifact_id)
    return [
        {"version": v.version, "author": v.author, "created_at": v.created_at.isoformat() if v.created_at else None,
         "chars": len(v.content or "")}
        for v in a.versions
    ]


COLLAB_KINDS = ("markdown", "html")
COLLAB_AUDIENCE = "cwp-collab"


def collab_room(artifact: WorkspaceArtifact) -> str:
    return f"artifact-{artifact.id}"


def _collab_color(user_id: str) -> str:
    return "#" + hashlib.sha256(str(user_id).encode()).hexdigest()[:6]


def collab_ticket(db: Session, session: ConversationSession, user: User, artifact_id: str) -> dict[str, Any]:
    """Token corto para entrar en la sala de coedición de un artefacto (servidor collab)."""
    from jose import jwt

    from app.core.config import settings

    a = get_artifact(db, session, artifact_id)
    if a.kind not in COLLAB_KINDS:
        raise WorkspaceError("Este artefacto no se coedita con el editor de texto", 400)
    minutes = max(1, int(settings.COLLAB_TOKEN_MINUTES or 60))
    room = collab_room(a)
    name = (user.display_name or user.email or "usuario")[:80]
    token = jwt.encode(
        {"room": room, "sub": str(user.id), "name": name, "aud": COLLAB_AUDIENCE,
         "exp": datetime.utcnow() + timedelta(minutes=minutes)},
        settings.COLLAB_SECRET or settings.JWT_SECRET,
        algorithm="HS256",
    )
    return {"room": room, "token": token, "url": settings.COLLAB_PUBLIC_URL, "expires_in": minutes * 60,
            "user": {"name": name, "color": _collab_color(str(user.id))}}


# ─────────────────────────── tools de la sesión ───────────────────────────


@dataclass
class SessionTool:
    server: McpServer
    tool: McpTool

    @property
    def governance(self) -> str:
        return normalize_governance(self.tool.governance)


# Tool interna (no MCP): publica un mensaje en el bus como la persona que pulsa
# el botón — habilita botones «avisar al agente X» en artefactos html y apps.
T_AGENTE_MSG = "agente_mensajear"
BUS_SERVER_SLUG = "cwp-bus"


def _bus_session_tool() -> SessionTool:
    server = McpServer(slug=BUS_SERVER_SLUG, name="Bus de agentes")
    tool = McpTool(
        name=T_AGENTE_MSG,
        description="Deja un mensaje a otro agente del tenant en el bus interno.",
        governance="write",
        input_schema={
            "type": "object",
            "properties": {
                "destino": {"type": "string", "description": "Slug del agente destinatario (p. ej. «dw-07», también «dw-07@departamento»)."},
                "canal": {"type": "string", "description": "Canal del bus (sin #) como alternativa a destino."},
                "mensaje": {"type": "string", "description": "Texto del mensaje."},
                "asunto": {"type": "string", "description": "Asunto opcional."},
            },
            "required": ["mensaje"],
        },
    )
    return SessionTool(server=server, tool=tool)


def session_tools(db: Session, session: ConversationSession, user: User) -> dict[str, SessionTool]:
    """Tools que esta sesión puede usar: MCP (concesión del agente ∩ rol) + bus interno."""
    from app.services.agent_chat_engine import _agent_servers, _combined_tool_allowed, _load_agent_with_grants
    from app.services.agent_tool_access import resolve_agent_tool_access
    from app.services.user_tool_access import resolve_user_tool_access

    agent = _load_agent_with_grants(db, session.agent)
    if agent is None:
        return {}
    allowed = _combined_tool_allowed(resolve_agent_tool_access(agent), resolve_user_tool_access(db, user))
    out: dict[str, SessionTool] = {}
    for server in _agent_servers(agent).values():
        for tool in server.tools or []:
            if tool.name in out or not is_offered_to_model(tool.governance):
                continue
            if allowed(tool, server):
                out[tool.name] = SessionTool(server=server, tool=tool)
    out.setdefault(T_AGENTE_MSG, _bus_session_tool())
    return out


def _first_line(text: str | None) -> str:
    return (text or "").strip().split("\n", 1)[0][:200]


def list_session_apps(db: Session, session: ConversationSession, user: User) -> list[dict[str, Any]]:
    """Pantallas disponibles: tools concedidas que declaran un recurso ``ui://``."""
    apps = []
    for name, st in sorted(session_tools(db, session, user).items()):
        if not st.tool.ui_resource_uri:
            continue
        schema = st.tool.input_schema if isinstance(st.tool.input_schema, dict) else {}
        apps.append({
            "tool": name,
            "server": st.server.slug,
            "server_name": st.server.name,
            "resource_uri": st.tool.ui_resource_uri,
            "title": _first_line(st.tool.description) or name,
            "governance": st.governance,
            "requires_args": bool(schema.get("required")),
        })
    return apps


def _require_tool(db: Session, session: ConversationSession, user: User, tool_name: str) -> SessionTool:
    st = session_tools(db, session, user).get(tool_name)
    if st is None:
        raise WorkspaceError(f"Tool no concedida en esta conversación: {tool_name}", 403)
    return st


def read_ui_resource(db: Session, session: ConversationSession, user: User, tool_name: str) -> dict[str, Any]:
    """HTML de la pantalla de una tool concedida (solo su ``ui://`` declarado)."""
    from app.services.mcp_client import MCP_APP_MIME, read_mcp_resource

    st = _require_tool(db, session, user, tool_name)
    uri = st.tool.ui_resource_uri
    if not uri:
        raise WorkspaceError(f"{tool_name} no declara pantalla", 404)
    res = read_mcp_resource(st.server, uri)
    if not res.get("ok"):
        raise WorkspaceError(f"No se pudo leer la pantalla: {res.get('error')}", 502)
    ui_meta = (res.get("meta") or {}).get("ui") if isinstance(res.get("meta"), dict) else None
    return {
        "tool": tool_name,
        "server": st.server.slug,
        "uri": uri,
        "mime_type": res.get("mime_type") or MCP_APP_MIME,
        "html": res.get("text") or "",
        "csp": (ui_meta or {}).get("csp") if isinstance(ui_meta, dict) else None,
    }


# ─────────────────────────── riesgo ───────────────────────────


def assess_risk(db: Session, session: ConversationSession, st: SessionTool) -> tuple[str, list[str]]:
    """Nivel de riesgo vivo de una escritura: gobierno de la tool + salud reciente del agente."""
    gov = st.governance
    reasons: list[str] = []
    if gov == GOVERNANCE_READ:
        return RISK_LOW, ["solo lectura"]
    if gov == GOVERNANCE_WRITE:
        level = RISK_MEDIUM
        reasons.append("escritura interna en CWP")
    else:
        level = RISK_HIGH
        reasons.append(f"efecto fuera de CWP ({st.server.name or st.server.slug})")
    try:
        from app.services.governance_service import compute_risk_score, get_governance

        score = compute_risk_score(db, str(session.agent_id))
        threshold = float(get_governance(db, str(session.tenant_id)).risk_threshold or 0.7)
        if score >= threshold:
            level = RISK_CRITICAL
            reasons.append(f"riesgo operativo del agente {score:.2f} ≥ umbral {threshold:.2f}")
    except Exception as exc:  # noqa: BLE001 — sin telemetría el riesgo es el del gobierno de la tool
        logger.debug("Riesgo del agente no disponible", extra_data={"error": str(exc)})
    return level, reasons


# ─────────────────────────── acciones con confirmación ───────────────────────────


def action_out(a: WorkspaceAction) -> dict[str, Any]:
    return {
        "id": str(a.id),
        "session_id": str(a.session_id),
        "origin": a.origin,
        "server": a.server_slug,
        "tool": a.tool_name,
        "arguments": a.arguments or {},
        "governance": a.governance,
        "risk_level": a.risk_level,
        "risk_reasons": a.risk_reasons or [],
        "status": a.status,
        "result": a.result,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "decided_at": a.decided_at.isoformat() if a.decided_at else None,
    }


def _audit(db: Session, session: ConversationSession, user: User | None, action: str, detail: str, result: str = "OK"):
    from app.services.inbox_service import record_audit

    record_audit(
        db,
        correlation_id=session.correlation_id,
        actor_type="user" if user is not None else "agent",
        actor_label=(user.display_name if user is not None else "agente")[:120],
        action=action,
        detail=detail[:500],
        result=result,
        session_id=session.id,
        user_id=user.id if user is not None else None,
        agent_id=session.agent_id,
    )


def create_pending_action(
    db: Session,
    session: ConversationSession,
    user: User,
    st: SessionTool,
    arguments: dict[str, Any],
    *,
    origin: str,
) -> WorkspaceAction:
    level, reasons = assess_risk(db, session, st)
    a = WorkspaceAction(
        session_id=session.id,
        user_id=user.id,
        origin=origin,
        server_slug=st.server.slug,
        tool_name=st.tool.name,
        arguments=arguments or {},
        governance=st.governance,
        risk_level=level,
        risk_reasons=reasons,
        status=ACTION_PENDING,
    )
    db.add(a)
    db.flush()
    _audit(db, session, user, "acción pendiente de confirmación", f"{st.server.slug} · {st.tool.name} · riesgo {level}")
    return a


def list_actions(db: Session, session: ConversationSession, status: str | None = None) -> list[WorkspaceAction]:
    q = db.query(WorkspaceAction).filter(WorkspaceAction.session_id == session.id)
    if status:
        q = q.filter(WorkspaceAction.status == status)
    return q.order_by(WorkspaceAction.created_at).all()


def _get_action(db: Session, session: ConversationSession, action_id: str) -> WorkspaceAction:
    a = (
        db.query(WorkspaceAction)
        .filter(WorkspaceAction.id == action_id, WorkspaceAction.session_id == session.id)
        .first()
    )
    if a is None:
        raise WorkspaceError("Acción no encontrada", 404)
    if a.status != ACTION_PENDING:
        raise WorkspaceError(f"La acción ya está {a.status}", 409, {"action": action_out(a)})
    return a


def _run_bus_message(db: Session, session: ConversationSession, arguments: dict[str, Any]) -> dict[str, Any]:
    from app.services import agent_bus as BUS

    destino = str(arguments.get("destino") or "").strip() or None
    canal = str(arguments.get("canal") or "").strip().lstrip("#") or None
    if not destino and not canal:
        return {"ok": False, "error": "Indica «destino» (slug del agente) o «canal»"}
    user = session.user if getattr(session, "user", None) is not None else db.get(User, session.user_id)
    try:
        msg = BUS.publish(
            db,
            sender_kind="persona",
            sender_ref=str(session.user_id),
            sender_label=BUS._user_label(user) if user is not None else "usuario",
            body=str(arguments.get("mensaje") or ""),
            recipient=destino,
            channel=canal,
            subject=str(arguments.get("asunto") or "").strip() or None,
        )
    except Exception as exc:  # BusError y validaciones del bus
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "data": {"mensaje_id": str(msg.id), "hilo": msg.thread_id, "para": destino or f"#{canal}"}}


def _run_tool(db: Session, session: ConversationSession, st: SessionTool, arguments: dict[str, Any]) -> dict[str, Any]:
    from app.services.agent_chat_engine import _execute_tool

    if st.tool.name == T_AGENTE_MSG:
        return _run_bus_message(db, session, arguments)

    content, _trace, _denied = _execute_tool(
        st.tool.name, arguments, {st.tool.name: st.server}, db=db, session=session, agent=session.agent
    )
    try:
        parsed = json.loads(content)
    except (TypeError, json.JSONDecodeError):
        parsed = {"ok": False, "error": "Respuesta no JSON del conector", "raw": str(content)[:500]}
    return parsed if isinstance(parsed, dict) else {"ok": True, "data": parsed}


def _result_ok(result: dict[str, Any]) -> bool:
    data = result.get("data")
    if isinstance(data, dict) and (data.get("ok") is False or "error" in data):
        return False
    return bool(result.get("ok", True)) and "error" not in result


def _clip_result(result: dict[str, Any]) -> dict[str, Any]:
    raw = json.dumps(result, ensure_ascii=False, default=str)
    if len(raw) <= MAX_STORED_RESULT_CHARS:
        return result
    return {"ok": _result_ok(result), "recortado": True, "resumen": raw[:2000]}


def call_tool_from_ui(
    db: Session, session: ConversationSession, user: User, tool_name: str, arguments: dict[str, Any] | None
) -> dict[str, Any]:
    """Puente de una pantalla: lectura → se ejecuta; escritura → acción pendiente de confirmación."""
    st = _require_tool(db, session, user, tool_name)
    args = arguments if isinstance(arguments, dict) else {}
    if st.governance == GOVERNANCE_READ:
        return {"status": "done", "result": _run_tool(db, session, st, args)}
    if st.governance not in WRITE_GOVERNANCE:
        raise WorkspaceError(f"{tool_name} no está clasificada", 403)
    action = create_pending_action(db, session, user, st, args, origin="ui")
    db.commit()
    return {"status": "confirmation_required", "action": action_out(action)}


def _note_for_agent(db: Session, session: ConversationSession, a: WorkspaceAction, text: str) -> None:
    """Deja constancia en la conversación para que el agente vea el desenlace en el siguiente turno."""
    from app.services.chat_markdown import markdown_to_safe_html

    db.add(ConversationMessage(session_id=session.id, role="agent", content_html=markdown_to_safe_html(text),
                               content_blocks=[{"type": "workspace_action", "action_id": str(a.id)}]))


def _tools_for_action(db: Session, session: ConversationSession, user: User) -> dict[str, SessionTool]:
    """Las apps standalone confirman por rol de quien las abre (sin el agente productor)."""
    if session.status == "app":
        from app.services.department_apps import app_tools
        return app_tools(db, user)
    return session_tools(db, session, user)


def confirm_action(db: Session, session: ConversationSession, user: User, action_id: str) -> WorkspaceAction:
    a = _get_action(db, session, action_id)
    st = _tools_for_action(db, session, user).get(a.tool_name)
    if st is None or st.server.slug != a.server_slug:
        a.status, a.decided_at = ACTION_FAILED, datetime.utcnow()
        a.result = {"ok": False, "error": "La tool ya no está concedida"}
        db.commit()
        raise WorkspaceError("La tool ya no está concedida en esta conversación", 403, {"action": action_out(a)})
    result = _run_tool(db, session, st, dict(a.arguments or {}))
    ok = _result_ok(result)
    a.status = ACTION_EXECUTED if ok else ACTION_FAILED
    a.result = _clip_result(result)
    a.decided_at = datetime.utcnow()
    _audit(db, session, user, "acción confirmada", f"{a.server_slug} · {a.tool_name} · riesgo {a.risk_level}",
           "OK" if ok else "ERROR")
    if a.origin == ACTOR_AGENT:
        estado = "ejecutada" if ok else "falló"
        resumen = json.dumps(a.result, ensure_ascii=False, default=str)[:1500]
        _note_for_agent(db, session, a, f"**Acción confirmada por el usuario** · `{a.tool_name}` {estado}.\n\n"
                                         f"Resultado: `{resumen}`")
    db.commit()
    return a


def reject_action(db: Session, session: ConversationSession, user: User, action_id: str, reason: str = "") -> WorkspaceAction:
    a = _get_action(db, session, action_id)
    a.status = ACTION_REJECTED
    a.decided_at = datetime.utcnow()
    a.result = {"ok": False, "error": "Rechazada por el usuario", "motivo": (reason or "")[:500]}
    _audit(db, session, user, "acción rechazada", f"{a.server_slug} · {a.tool_name}", "RECHAZADA")
    if a.origin == ACTOR_AGENT:
        _note_for_agent(db, session, a, f"**Acción rechazada por el usuario** · `{a.tool_name}` no se ejecutó."
                                         + (f" Motivo: {reason[:300]}" if reason else ""))
    db.commit()
    return a


def defer_agent_write(
    db: Session, session: ConversationSession, user: User | None, tool_name: str, server: McpServer,
    tool: McpTool | None, arguments: dict[str, Any],
) -> str | None:
    """Chat: una escritura del agente no se ejecuta; queda pendiente de confirmación.

    Devuelve el contenido de tool para el modelo, o None si la tool no es de escritura.
    """
    gov = normalize_governance(tool.governance if tool is not None else None)
    if gov not in WRITE_GOVERNANCE or tool is None or user is None:
        return None
    a = create_pending_action(db, session, user, SessionTool(server=server, tool=tool), arguments, origin=ACTOR_AGENT)
    return json.dumps(
        {
            "ok": False,
            "pendiente_confirmacion": True,
            "id_accion": str(a.id),
            "riesgo": a.risk_level,
            "mensaje": (
                "La acción NO se ha ejecutado todavía: el usuario debe confirmarla en la interfaz. "
                "Explícale brevemente qué hará y espera su decisión; no repitas la llamada."
            ),
        },
        ensure_ascii=False,
    )
