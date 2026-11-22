"""CWP10 · F2: apps de departamento (pantallas promovidas con doble firma)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.inbox import _require_inbox_csrf, _require_inbox_user
from app.api.workspace import _error, _session
from app.core.database import get_db
from app.models.user import User
from app.services import department_apps as D
from app.services.workspace_service import WorkspaceError

router = APIRouter()


class AppIn(BaseModel):
    session_id: str
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    kind: str
    spec: dict[str, Any] = Field(default_factory=dict)


class DecisionIn(BaseModel):
    note: str = ""


@router.get("")
def list_apps(status: str | None = None, db: Session = Depends(get_db), user: User = Depends(_require_inbox_user)):
    from app.core.dependencies import _is_platform_superadmin

    apps = D.list_apps(db, user, status)
    prefs = D.pref_map(db, user, [str(a.id) for a in apps])
    return {"apps": [D.app_out(a, prefs.get(str(a.id))) for a in apps],
            "can_approve": D.can_approve(db, user), "can_delete": _is_platform_superadmin(db, user),
            "user_id": str(user.id)}


class PrefIn(BaseModel):
    favorite: bool | None = None
    folder: str | None = None


@router.put("/{app_id}/pref")
def set_pref(app_id: str, body: PrefIn, db: Session = Depends(get_db), user: User = Depends(_require_inbox_csrf)):
    fields = body.model_dump(exclude_unset=True)
    try:
        pref = D.set_pref(db, user, app_id,
                          favorite=fields.get("favorite", D._UNSET), folder=fields.get("folder", D._UNSET))
    except WorkspaceError as exc:
        return _error(exc)
    db.commit()
    return {"ok": True, "favorite": bool(pref.favorite), "folder": pref.folder}


@router.delete("/{app_id}")
def delete_app(app_id: str, db: Session = Depends(get_db), user: User = Depends(_require_inbox_csrf)):
    try:
        D.delete_app(db, user, app_id)
    except WorkspaceError as exc:
        return _error(exc)
    db.commit()
    return {"ok": True}


@router.post("", status_code=201)
def create_app(body: AppIn, db: Session = Depends(get_db), user: User = Depends(_require_inbox_csrf)):
    session = _session(db, body.session_id, user)
    try:
        a = D.save_from_session(db, session, user, name=body.name, kind=body.kind, spec=body.spec,
                                description=body.description)
    except WorkspaceError as exc:
        return _error(exc)
    db.commit()
    return D.app_out(a)


def _act(db: Session, fn):
    try:
        a = fn()
    except WorkspaceError as exc:
        return _error(exc)
    db.commit()
    return D.app_out(a)


@router.post("/{app_id}/submit")
def submit(app_id: str, db: Session = Depends(get_db), user: User = Depends(_require_inbox_csrf)):
    return _act(db, lambda: D.submit(db, user, app_id))


@router.post("/{app_id}/approve")
def approve(app_id: str, body: DecisionIn, db: Session = Depends(get_db), user: User = Depends(_require_inbox_csrf)):
    return _act(db, lambda: D.decide(db, user, app_id, approve=True, note=body.note))


@router.post("/{app_id}/reject")
def reject(app_id: str, body: DecisionIn, db: Session = Depends(get_db), user: User = Depends(_require_inbox_csrf)):
    return _act(db, lambda: D.decide(db, user, app_id, approve=False, note=body.note))


@router.post("/{app_id}/open")
def open_app(app_id: str, db: Session = Depends(get_db), user: User = Depends(_require_inbox_csrf)):
    try:
        out = D.open_app(db, user, app_id)
    except WorkspaceError as exc:
        return _error(exc)
    db.commit()
    return out


class ToolCallIn(BaseModel):
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)


@router.post("/{app_id}/tools/call")
def call_tool(app_id: str, body: ToolCallIn, db: Session = Depends(get_db), user: User = Depends(_require_inbox_csrf)):
    try:
        out = D.call_tool_from_app(db, user, app_id, body.tool, body.arguments)
    except WorkspaceError as exc:
        return _error(exc)
    db.commit()
    return out
