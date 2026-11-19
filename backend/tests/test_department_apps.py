"""Apps de departamento: guardar una pantalla, proponerla y publicarla con segunda firma."""
from unittest.mock import patch
from uuid import uuid4

import pytest

from app.core.security import get_password_hash
from app.models.department_app import DepartmentApp
from app.models.user import User
from app.services import department_apps as D
from app.services.workspace_service import WorkspaceError
from tests.test_agent_workspace import chat, db  # noqa: F401 — fixtures compartidas

SURFACE = {"title": "Alta", "components": [{"id": "root", "component": "Text", "text": "Hola"}], "data": {}}


def _other_user(db):
    from app.core.tenancy import require_tenant_id
    from app.models.tenant import TenantMembership

    u = User(email=f"ap.{uuid4().hex[:8]}@example.com", hashed_password=get_password_hash("x"), first_name="A",
             last_name="P", is_active=True, is_verified=True)
    db.add(u)
    db.flush()
    db.add(TenantMembership(tenant_id=require_tenant_id(), user_id=u.id))
    db.commit()
    return u


def test_ciclo_de_publicacion_con_doble_firma(db, chat):  # noqa: F811
    a = D.save_from_session(db, chat.session, chat.user, name="Alta de clientes", kind="a2ui", spec={"surface": SURFACE})
    db.commit()
    assert a.status == "draft" and a.spec["surface"]["components"][0]["id"] == "root"
    D.submit(db, chat.user, str(a.id))
    with pytest.raises(WorkspaceError, match="otra persona"):
        D.decide(db, chat.user, str(a.id), approve=True)
    otro = _other_user(db)
    with patch.object(D, "can_approve", return_value=False), pytest.raises(WorkspaceError, match="permiso"):
        D.decide(db, otro, str(a.id), approve=True)
    with patch.object(D, "can_approve", return_value=True):
        D.decide(db, otro, str(a.id), approve=True, note="ok")
    assert a.status == "published" and str(a.approved_by) == str(otro.id)
    db.query(DepartmentApp).filter(DepartmentApp.id == a.id).delete()
    db.query(User).filter(User.id == otro.id).delete()
    db.commit()


def test_mcp_app_exige_tool_con_pantalla_concedida(db, chat):  # noqa: F811
    with patch.object(D, "session_tools", return_value={}), pytest.raises(WorkspaceError):
        D.save_from_session(db, chat.session, chat.user, name="Mesa", kind="mcp_app", spec={"tool": "wp_mesa_editorial"})
    with pytest.raises(WorkspaceError, match="no válida"):
        D.save_from_session(db, chat.session, chat.user, name="X", kind="a2ui", spec={"surface": {"components": []}})
