"""CWP10 · F2: apps de departamento. Una pantalla útil (MCP App o A2UI) se guarda, se propone y,
con la firma de otra persona autorizada, queda publicada para todo el departamento.

La app no copia permisos: al abrirla se crea una conversación con su agente y las tools siguen
pasando por la concesión (agente ∩ rol de quien la abre) y la confirmación de escrituras.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.agent import Agent
from app.models.conversation import ConversationSession
from app.models.department_app import APP_DRAFT, APP_PENDING, APP_PUBLISHED, APP_REJECTED, DepartmentApp
from app.models.user import User
from app.services.workspace_service import WorkspaceError, session_tools

APP_KINDS = ("mcp_app", "a2ui", "html")
# Las composiciones HTML (artefactos vivos del lienzo) se publican al guardar:
# son contenido autocontenido y sandboxed, sin llamadas a tools — no requieren firma.
MAX_APP_HTML_CHARS = 2_000_000


def app_out(a: DepartmentApp) -> dict[str, Any]:
    return {
        "id": str(a.id), "agent_id": str(a.agent_id), "name": a.name, "description": a.description,
        "kind": a.kind, "spec": a.spec or {}, "status": a.status, "created_by": str(a.created_by),
        "approved_by": str(a.approved_by) if a.approved_by else None,
        "decided_at": a.decided_at.isoformat() if a.decided_at else None, "decision_note": a.decision_note,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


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


def open_app(db: Session, user: User, app_id: str) -> dict[str, Any]:
    from app.services.inbox_helpers import agent_accessible_by_user
    from app.services.inbox_service import create_session

    a = _get(db, app_id)
    if a.status != APP_PUBLISHED and str(a.created_by) != str(user.id):
        raise WorkspaceError("La app no está publicada", 403)
    agent = db.get(Agent, a.agent_id)
    if agent is None or not agent_accessible_by_user(agent, user, db):
        raise WorkspaceError("No tienes acceso al agente de esta app", 403)
    session = create_session(db, user, agent)
    return {"session_id": str(session.id), "app": app_out(a)}
