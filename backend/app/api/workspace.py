"""Agent Workspace (CWP10): lienzo de artefactos, pantallas MCP Apps y acciones con confirmación.

Todas las rutas cuelgan de una conversación del usuario: ``/api/inbox/sessions/{id}/workspace``.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.inbox import _require_inbox_csrf, _require_inbox_user
from app.core.database import get_db
from app.models.user import User
from app.services import workspace_service as W
from app.services.inbox_service import get_session_for_user

router = APIRouter()
# Rutas que llama el Document Server de ONLYOFFICE (sin cookie: token firmado por CWP).
office_router = APIRouter()


class ArtifactCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    kind: str = "markdown"
    content: str = ""


class ArtifactUpdateIn(BaseModel):
    content: str | None = None
    base_version: int | None = None
    title: str | None = None


class OfficeArtifactIn(BaseModel):
    kind: str | None = None
    file_id: str | None = None
    title: str | None = None


class ToolCallIn(BaseModel):
    tool: str = Field(min_length=1, max_length=120)
    arguments: dict[str, Any] = Field(default_factory=dict)


class RejectIn(BaseModel):
    reason: str = ""


def _session(db: Session, session_id: str, user: User):
    session = get_session_for_user(db, session_id, user)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    return session


def _error(exc: W.WorkspaceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc), **exc.payload})


@router.get("/sessions/{session_id}/workspace/artifacts")
def list_artifacts(session_id: str, db: Session = Depends(get_db), user: User = Depends(_require_inbox_user)):
    session = _session(db, session_id, user)
    return [W.artifact_out(a, with_content=False) for a in W.list_artifacts(db, session)]


@router.post("/sessions/{session_id}/workspace/artifacts", status_code=201)
def create_artifact(session_id: str, body: ArtifactCreateIn, db: Session = Depends(get_db),
                    user: User = Depends(_require_inbox_csrf)):
    session = _session(db, session_id, user)
    try:
        a = W.create_artifact(db, session, title=body.title, kind=body.kind, content=body.content,
                              author=W.user_actor(user))
    except W.WorkspaceError as exc:
        return _error(exc)
    db.commit()
    return W.artifact_out(a)


@router.get("/sessions/{session_id}/workspace/artifacts/{artifact_id}")
def get_artifact(session_id: str, artifact_id: str, db: Session = Depends(get_db),
                 user: User = Depends(_require_inbox_user)):
    session = _session(db, session_id, user)
    try:
        return W.artifact_out(W.get_artifact(db, session, artifact_id))
    except W.WorkspaceError as exc:
        return _error(exc)


@router.put("/sessions/{session_id}/workspace/artifacts/{artifact_id}")
def update_artifact(session_id: str, artifact_id: str, body: ArtifactUpdateIn, db: Session = Depends(get_db),
                    user: User = Depends(_require_inbox_csrf)):
    session = _session(db, session_id, user)
    try:
        a = W.update_artifact(db, session, artifact_id, content=body.content, base_version=body.base_version,
                              author=W.user_actor(user), title=body.title)
    except W.WorkspaceError as exc:
        return _error(exc)
    db.commit()
    return W.artifact_out(a)


@router.delete("/sessions/{session_id}/workspace/artifacts/{artifact_id}", status_code=204)
def delete_artifact(session_id: str, artifact_id: str, db: Session = Depends(get_db),
                    user: User = Depends(_require_inbox_csrf)):
    session = _session(db, session_id, user)
    try:
        W.delete_artifact(db, session, artifact_id, user)
    except W.WorkspaceError as exc:
        return _error(exc)
    db.commit()
    return Response(status_code=204)


@router.post("/sessions/{session_id}/workspace/artifacts/office", status_code=201)
def create_office_artifact(session_id: str, body: OfficeArtifactIn, db: Session = Depends(get_db),
                           user: User = Depends(_require_inbox_csrf)):
    from app.services.workspace_office import create_office_artifact as create

    session = _session(db, session_id, user)
    try:
        a = create(db, session, author=W.user_actor(user), kind=body.kind, file_id=body.file_id, title=body.title)
    except W.WorkspaceError as exc:
        return _error(exc)
    db.commit()
    return W.artifact_out(a)


@router.get("/sessions/{session_id}/workspace/artifacts/{artifact_id}/office")
def office_config(session_id: str, artifact_id: str, db: Session = Depends(get_db),
                  user: User = Depends(_require_inbox_user)):
    from app.services.workspace_office import editor_config

    session = _session(db, session_id, user)
    try:
        return editor_config(db, session, user, artifact_id)
    except W.WorkspaceError as exc:
        return _error(exc)


@router.get("/sessions/{session_id}/workspace/artifacts/{artifact_id}/collab")
def artifact_collab(session_id: str, artifact_id: str, db: Session = Depends(get_db),
                    user: User = Depends(_require_inbox_user)):
    session = _session(db, session_id, user)
    try:
        return W.collab_ticket(db, session, user, artifact_id)
    except W.WorkspaceError as exc:
        return _error(exc)


@router.get("/sessions/{session_id}/workspace/artifacts/{artifact_id}/versions")
def artifact_versions(session_id: str, artifact_id: str, db: Session = Depends(get_db),
                      user: User = Depends(_require_inbox_user)):
    session = _session(db, session_id, user)
    try:
        return W.list_versions(db, session, artifact_id)
    except W.WorkspaceError as exc:
        return _error(exc)


@router.get("/sessions/{session_id}/workspace/apps")
def list_apps(session_id: str, db: Session = Depends(get_db), user: User = Depends(_require_inbox_user)):
    return W.list_session_apps(db, _session(db, session_id, user), user)


@router.get("/sessions/{session_id}/workspace/ui-resource")
def ui_resource(session_id: str, tool: str, db: Session = Depends(get_db), user: User = Depends(_require_inbox_user)):
    session = _session(db, session_id, user)
    try:
        return W.read_ui_resource(db, session, user, tool)
    except W.WorkspaceError as exc:
        return _error(exc)


@router.post("/sessions/{session_id}/workspace/tools/call")
def ui_tool_call(session_id: str, body: ToolCallIn, db: Session = Depends(get_db),
                 user: User = Depends(_require_inbox_csrf)):
    session = _session(db, session_id, user)
    try:
        return W.call_tool_from_ui(db, session, user, body.tool, body.arguments)
    except W.WorkspaceError as exc:
        return _error(exc)


@router.get("/sessions/{session_id}/workspace/actions")
def list_actions(session_id: str, status: str | None = None, db: Session = Depends(get_db),
                 user: User = Depends(_require_inbox_user)):
    session = _session(db, session_id, user)
    return [W.action_out(a) for a in W.list_actions(db, session, status)]


@router.post("/sessions/{session_id}/workspace/actions/{action_id}/confirm")
def confirm_action(session_id: str, action_id: str, db: Session = Depends(get_db),
                   user: User = Depends(_require_inbox_csrf)):
    session = _session(db, session_id, user)
    try:
        return W.action_out(W.confirm_action(db, session, user, action_id))
    except W.WorkspaceError as exc:
        return _error(exc)


@router.post("/sessions/{session_id}/workspace/actions/{action_id}/reject")
def reject_action(session_id: str, action_id: str, body: RejectIn, db: Session = Depends(get_db),
                  user: User = Depends(_require_inbox_csrf)):
    session = _session(db, session_id, user)
    try:
        return W.action_out(W.reject_action(db, session, user, action_id, body.reason))
    except W.WorkspaceError as exc:
        return _error(exc)


def _office_artifact(db: Session, artifact_id: str, token: str, purpose: str):
    """Valida el token de CWP y entra en la empresa del artefacto (no hay usuario en sesión)."""
    from app.core.tenancy import system_scope
    from app.models.workspace import WorkspaceArtifact
    from app.services.workspace_office import verify_cwp_token

    claims = verify_cwp_token(token, artifact_id, purpose)
    with system_scope():
        a = db.query(WorkspaceArtifact).filter(WorkspaceArtifact.id == artifact_id).first()
    if a is None or str(a.tenant_id) != claims.get("tid"):
        raise W.WorkspaceError("Artefacto no encontrado", 404)
    return a


@office_router.get("/files/{artifact_id}")
def office_file(artifact_id: str, t: str, db: Session = Depends(get_db)):
    from app.core.tenancy import tenant_scope
    from app.services.workspace_office import _current_file
    from app.services.conversation_file_service import load_conversation_file_content

    try:
        a = _office_artifact(db, artifact_id, t, "download")
        with tenant_scope(str(a.tenant_id)):
            cf = _current_file(db, a)
            content = load_conversation_file_content(cf)
    except W.WorkspaceError as exc:
        return _error(exc)
    return Response(content=content, media_type=cf.content_type or "application/octet-stream")


@office_router.post("/callback/{artifact_id}")
async def office_callback(artifact_id: str, t: str, request: Request, db: Session = Depends(get_db),
                          authorization: str | None = Header(default=None)):
    from app.core.tenancy import tenant_scope
    from app.services.workspace_office import handle_callback

    try:
        body = await request.json()
    except ValueError:
        body = {}
    try:
        a = _office_artifact(db, artifact_id, t, "callback")
        with tenant_scope(str(a.tenant_id)):
            return handle_callback(db, a, body if isinstance(body, dict) else {}, authorization)
    except W.WorkspaceError as exc:
        # El Document Server reintenta si error != 0; se registra y se le devuelve el fallo.
        return JSONResponse(status_code=200, content={"error": 1, "message": str(exc)})
