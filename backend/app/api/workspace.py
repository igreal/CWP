"""Agent Workspace (CWP10): lienzo de artefactos, pantallas MCP Apps y acciones con confirmación.

Todas las rutas cuelgan de una conversación del usuario: ``/api/inbox/sessions/{id}/workspace``.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.inbox import _require_inbox_csrf, _require_inbox_user
from app.core.database import get_db
from app.models.user import User
from app.services import workspace_service as W
from app.services.inbox_service import get_session_for_user

router = APIRouter()


class ArtifactCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    kind: str = "markdown"
    content: str = ""


class ArtifactUpdateIn(BaseModel):
    content: str
    base_version: int | None = None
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
