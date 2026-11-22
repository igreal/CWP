"""CWP10 · F2: apps de departamento. Una pantalla útil (MCP App o A2UI) se guarda, se propone y,
con la firma de otra persona autorizada, queda publicada para todo el departamento.

Las pantallas MCP/A2UI se abren en el chat: se crea una conversación con su agente y las tools
pasan por la concesión (agente ∩ rol de quien la abre) y la confirmación de escrituras.

Las apps HTML son composiciones standalone desvinculadas de su producción: se ejecutan fuera del
chat y sus ``cwp.callTool`` se resuelven por el ROL de quien las abre (sin agente). Las escrituras
siguen requiriendo confirmación del usuario.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.agent import Agent
from app.models.conversation import ConversationSession
from app.models.department_app import APP_DRAFT, APP_PENDING, APP_PUBLISHED, APP_REJECTED, DepartmentApp, DepartmentAppPref
from app.models.user import User
from app.services.workspace_service import (
    SessionTool,
    WRITE_GOVERNANCE,
    WorkspaceError,
    _run_tool,
    action_out,
    create_pending_action,
    session_tools,
)

APP_KINDS = ("mcp_app", "a2ui", "html")
# Las composiciones HTML (artefactos vivos del lienzo) se publican al guardar:
# contenido sandboxed cuyas tools se resuelven por el rol de quien las abre —
# no requieren segunda firma.
MAX_APP_HTML_CHARS = 2_000_000


def app_out(a: DepartmentApp, pref: "DepartmentAppPref | None" = None) -> dict[str, Any]:
    return {
        "id": str(a.id), "agent_id": str(a.agent_id), "name": a.name, "description": a.description,
        "kind": a.kind, "spec": a.spec or {}, "status": a.status, "created_by": str(a.created_by),
        "approved_by": str(a.approved_by) if a.approved_by else None,
        "decided_at": a.decided_at.isoformat() if a.decided_at else None, "decision_note": a.decision_note,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "favorite": bool(pref.favorite) if pref else False, "folder": (pref.folder or None) if pref else None,
    }


def pref_map(db: Session, user: User, app_ids: list[str]) -> dict[str, "DepartmentAppPref"]:
    if not app_ids:
        return {}
    rows = (
        db.query(DepartmentAppPref)
        .filter(DepartmentAppPref.user_id == user.id, DepartmentAppPref.app_id.in_(app_ids))
        .all()
    )
    return {str(p.app_id): p for p in rows}


_UNSET = object()


def set_pref(db: Session, user: User, app_id: str, *, favorite: Any = _UNSET, folder: Any = _UNSET) -> "DepartmentAppPref":
    """Upsert de la organización personal (favorito / carpeta) de una app."""
    a = _get(db, app_id)
    p = (
        db.query(DepartmentAppPref)
        .filter(DepartmentAppPref.app_id == a.id, DepartmentAppPref.user_id == user.id)
        .first()
    )
    if p is None:
        p = DepartmentAppPref(app_id=a.id, user_id=user.id, tenant_id=a.tenant_id)
        db.add(p)
    if favorite is not _UNSET:
        p.favorite = bool(favorite)
    if folder is not _UNSET:
        p.folder = (str(folder or "").strip()[:120] or None)
    db.flush()
    return p


def delete_app(db: Session, user: User, app_id: str) -> None:
    """Solo el superadministrador puede retirar una app del departamento."""
    from app.core.dependencies import _is_platform_superadmin

    if not _is_platform_superadmin(db, user):
        raise WorkspaceError("Solo el superadministrador puede eliminar apps del departamento", 403)
    a = _get(db, app_id)
    db.query(DepartmentAppPref).filter(DepartmentAppPref.app_id == a.id).delete()
    db.delete(a)


def save_from_session(db: Session, session: ConversationSession, user: User, *, name: str, kind: str,
                      spec: dict[str, Any], description: str = "") -> DepartmentApp:
    name = (name or "").strip()[:120]
    if not name:
        raise WorkspaceError("La app necesita un nombre")
    if kind not in APP_KINDS:
        raise WorkspaceError(f"Tipo de app no soportado: {kind}")
    if kind == "mcp_app":
        tool = str((spec or {}).get("tool") or "")
        st = session_tools(db, session, user).get(tool)
        if st is None or not st.tool.ui_resource_uri:
            raise WorkspaceError("La pantalla no corresponde a una tool con UI concedida en esta conversación", 403)
        clean = {"tool": tool, "server": st.server.slug, "tool_input": dict((spec or {}).get("tool_input") or {})}
        status = APP_DRAFT
    elif kind == "html":
        html = str((spec or {}).get("html") or "")
        if not html.strip():
            raise WorkspaceError("La app HTML necesita el documento en spec.html")
        if len(html) > MAX_APP_HTML_CHARS:
            raise WorkspaceError(f"El documento supera {MAX_APP_HTML_CHARS} caracteres", 413)
        clean = {"html": html}
        status = APP_PUBLISHED
    else:
        from app.services.a2ui import A2uiError, validate_surface

        surface = (spec or {}).get("surface") or {}
        try:
            clean = {"surface": validate_surface(surface.get("components"), surface.get("data"),
                                                 title=surface.get("title") or name)}
        except A2uiError as exc:
            raise WorkspaceError(f"Pantalla no válida: {exc}") from exc
        status = APP_DRAFT
    a = DepartmentApp(agent_id=session.agent_id, name=name, description=(description or "")[:2000] or None,
                      kind=kind, spec=clean, status=status, created_by=user.id,
                      approved_by=user.id if status == APP_PUBLISHED else None,
                      decided_at=datetime.utcnow() if status == APP_PUBLISHED else None)
    db.add(a)
    db.flush()
    return a


def list_apps(db: Session, user: User, status: str | None = None) -> list[DepartmentApp]:
    q = db.query(DepartmentApp)
    if status:
        q = q.filter(DepartmentApp.status == status)
    else:
        q = q.filter((DepartmentApp.status == APP_PUBLISHED) | (DepartmentApp.created_by == user.id)
                     | (DepartmentApp.status == APP_PENDING))
    return q.order_by(DepartmentApp.name).all()


def _get(db: Session, app_id: str) -> DepartmentApp:
    a = db.query(DepartmentApp).filter(DepartmentApp.id == app_id).first()
    if a is None:
        raise WorkspaceError("App no encontrada", 404)
    return a


def can_approve(db: Session, user: User) -> bool:
    from app.core.dependencies import _role_has_permission, is_platform_admin

    perm = settings.DEPARTMENT_APPS_APPROVER_PERMISSION
    return is_platform_admin(db, user) or bool(perm and _role_has_permission(db, user, perm))


def submit(db: Session, user: User, app_id: str) -> DepartmentApp:
    a = _get(db, app_id)
    if str(a.created_by) != str(user.id):
        raise WorkspaceError("Solo quien creó la app puede proponerla", 403)
    if a.status not in (APP_DRAFT, APP_REJECTED):
        raise WorkspaceError(f"La app ya está {a.status}", 409)
    a.status = APP_PENDING
    return a


def decide(db: Session, user: User, app_id: str, *, approve: bool, note: str = "") -> DepartmentApp:
    """Segunda firma: otra persona, con permiso de aprobación, publica o rechaza."""
    a = _get(db, app_id)
    if a.status != APP_PENDING:
        raise WorkspaceError("La app no está pendiente de aprobación", 409)
    if str(a.created_by) == str(user.id):
        raise WorkspaceError("La segunda firma tiene que ser de otra persona", 403)
    if not can_approve(db, user):
        raise WorkspaceError("No tienes permiso para aprobar apps del departamento", 403)
    a.status = APP_PUBLISHED if approve else APP_REJECTED
    a.approved_by = user.id if approve else None
    a.decided_at = datetime.utcnow()
    a.decision_note = (note or "")[:2000] or None
    return a


def _app_session(db: Session, user: User, app: DepartmentApp) -> ConversationSession | None:
    """Sesión contenedora de una app standalone (una por usuario y app).

    El agente productor queda solo como metadato: no se exige acceso a él y las
    tools se resuelven por el rol de quien abre la app. La sesión solo da
    contexto a acciones pendientes y auditoría.
    """
    ctx = f"dept-app:{app.id}"
    s = (
        db.query(ConversationSession)
        .filter(ConversationSession.user_id == user.id, ConversationSession.asset_ctx == ctx)
        .first()
    )
    if s is None:
        agent = db.get(Agent, app.agent_id)
        if agent is None:
            return None
        from app.services.inbox_helpers import new_correlation_id

        s = ConversationSession(
            correlation_id=new_correlation_id(),
            user_id=user.id,
            agent_id=agent.id,
            status="app",
            asset_ctx=ctx,
        )
        db.add(s)
        db.flush()
    return s


def app_tools(db: Session, user: User) -> dict[str, SessionTool]:
    """Tools MCP disponibles en una app standalone: la concesión del ROL de quien la abre."""
    from app.services.user_tool_access import resolve_user_tool_access
    from app.models.mcp_server import McpServer

    access = resolve_user_tool_access(db, user)
    out: dict[str, SessionTool] = {}
    for server in db.query(McpServer).filter(McpServer.status == "activo").all():
        for tool in server.tools or []:
            if tool.name in out:
                continue
            if access.is_tool_allowed(tool, server):
                out[tool.name] = SessionTool(server=server, tool=tool)
    from app.services.workspace_service import T_AGENTE_MSG, _bus_session_tool
    out.setdefault(T_AGENTE_MSG, _bus_session_tool())
    return out


def open_app(db: Session, user: User, app_id: str) -> dict[str, Any]:
    from app.services.inbox_helpers import agent_accessible_by_user
    from app.services.inbox_service import create_session

    a = _get(db, app_id)
    if a.status != APP_PUBLISHED and str(a.created_by) != str(user.id):
        raise WorkspaceError("La app no está publicada", 403)
    if a.kind == "html":
        session = _app_session(db, user, a)
        return {"session_id": str(session.id) if session else None, "app": app_out(a)}
    agent = db.get(Agent, a.agent_id)
    if agent is None or not agent_accessible_by_user(agent, user, db):
        raise WorkspaceError("No tienes acceso al agente de esta app", 403)
    session = create_session(db, user, agent)
    return {"session_id": str(session.id), "app": app_out(a)}


def call_tool_from_app(db: Session, user: User, app_id: str, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """cwp.callTool desde una app standalone: lectura directa, escritura con confirmación."""
    a = _get(db, app_id)
    if a.kind != "html":
        raise WorkspaceError("Esta app no admite llamadas sueltas", 400)
    if a.status != APP_PUBLISHED and str(a.created_by) != str(user.id):
        raise WorkspaceError("La app no está publicada", 403)
    st = app_tools(db, user).get(tool_name)
    if st is None:
        raise WorkspaceError(f"Tool no concedida a tu rol: {tool_name}", 403)
    session = _app_session(db, user, a)
    if session is None:
        raise WorkspaceError("Sin contexto de ejecución para esta app", 409)
    if st.governance in WRITE_GOVERNANCE:
        act = create_pending_action(db, session, user, st, dict(arguments or {}), origin="ui")
        return {"status": "confirmation_required", "action": action_out(act), "session_id": str(session.id)}
    return {"status": "done", "result": _run_tool(db, session, st, dict(arguments or {}))}
