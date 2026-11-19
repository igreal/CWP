"""CWP10 · Agent Workspace: artefactos versionados, puente UI→tools y confirmación de escrituras."""
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.security import get_password_hash
from app.models.agent import Agent
from app.models.conversation import ConversationMessage, ConversationSession
from app.models.user import User
from app.services import workspace_service as W
from app.services.mcp_client import tool_ui_resource_uri
from app.services.workspace_tools import execute_workspace_tool


@pytest.fixture
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def chat(db: Session):
    from app.core.tenancy import require_tenant_id
    from app.models.tenant import TenantMembership

    tag = uuid4().hex[:8]
    user = User(email=f"ws.{tag}@example.com", hashed_password=get_password_hash("x"), first_name="W",
                last_name="S", is_active=True, is_verified=True)
    agent = Agent(slug=f"ws_{tag}", name="Agente lienzo", enabled=True)
    db.add_all([user, agent])
    db.flush()
    db.add(TenantMembership(tenant_id=require_tenant_id(), user_id=user.id))
    session = ConversationSession(correlation_id=f"corr-ws-{tag}", user_id=user.id, agent_id=agent.id, status="new")
    db.add(session)
    db.commit()
    yield SimpleNamespace(user=user, agent=agent, session=session)
    from app.models.audit_event import AuditEvent
    from app.models.workspace import WorkspaceAction, WorkspaceArtifact

    db.rollback()
    from app.models.conversation_file import ConversationFile
    from app.models.workspace import WorkspaceArtifactVersion

    ids = [a.id for a in db.query(WorkspaceArtifact).filter(WorkspaceArtifact.session_id == session.id)]
    if ids:
        db.query(WorkspaceArtifactVersion).filter(WorkspaceArtifactVersion.artifact_id.in_(ids)).delete(
            synchronize_session=False)
    for model in (AuditEvent, WorkspaceAction, WorkspaceArtifact, ConversationMessage, ConversationFile):
        db.query(model).filter(model.session_id == session.id).delete(synchronize_session=False)
    db.query(ConversationSession).filter(ConversationSession.id == session.id).delete(synchronize_session=False)
    db.commit()


def _st(governance: str, name: str = "wp_tool"):
    server = SimpleNamespace(slug="mcp-demo", name="Demo")
    tool = SimpleNamespace(name=name, governance=governance, ui_resource_uri=None, description="", input_schema={})
    return W.SessionTool(server=server, tool=tool)


def test_ui_resource_uri_de_meta_y_de_model_extra():
    assert tool_ui_resource_uri(SimpleNamespace(meta={"ui": {"resourceUri": "ui://a/b"}})) == "ui://a/b"
    assert tool_ui_resource_uri(SimpleNamespace(meta=None, model_extra={"_meta": {"ui/resourceUri": "ui://c"}})) == "ui://c"
    assert tool_ui_resource_uri(SimpleNamespace(meta={"ui": {"resourceUri": "https://x"}})) is None
    assert tool_ui_resource_uri(SimpleNamespace(meta=None)) is None


def test_artefacto_versiona_y_detecta_conflicto(db, chat):
    a = W.create_artifact(db, chat.session, title="Guion", content="v1", author=W.user_actor(chat.user))
    db.commit()
    a = W.update_artifact(db, chat.session, str(a.id), content="v2", base_version=1, author=W.ACTOR_AGENT)
    db.commit()
    assert a.version == 2 and a.updated_by == W.ACTOR_AGENT
    with pytest.raises(W.WorkspaceError) as exc:
        W.update_artifact(db, chat.session, str(a.id), content="v3", base_version=1, author="user:x")
    assert exc.value.status_code == 409 and exc.value.payload["artifact"]["content"] == "v2"
    assert [v["version"] for v in W.list_versions(db, chat.session, str(a.id))] == [1, 2]


def test_tools_del_agente_sobre_el_lienzo(db, chat):
    import json

    out = json.loads(execute_workspace_tool(db, "artefacto_crear", {"titulo": "Notas", "contenido": "# Hola"},
                                            session=chat.session))
    aid = out["artefacto"]["id"]
    leido = json.loads(execute_workspace_tool(db, "artefacto_leer", {"id_artefacto": aid}, session=chat.session))
    assert leido["artefacto"]["content"] == "# Hola" and leido["artefacto"]["created_by"] == "agent"
    conflicto = json.loads(execute_workspace_tool(
        db, "artefacto_actualizar", {"id_artefacto": aid, "contenido": "x", "version_base": 7}, session=chat.session))
    assert conflicto["ok"] is False and conflicto["artifact"]["version"] == 1


def test_lectura_desde_pantalla_se_ejecuta_sin_confirmar(db, chat):
    st = _st("read")
    with patch.object(W, "session_tools", return_value={"wp_tool": st}), \
            patch.object(W, "_run_tool", return_value={"ok": True, "data": {"n": 1}}) as run:
        out = W.call_tool_from_ui(db, chat.session, chat.user, "wp_tool", {"q": 1})
    assert out == {"status": "done", "result": {"ok": True, "data": {"n": 1}}}
    run.assert_called_once()


def test_escritura_desde_pantalla_exige_confirmacion(db, chat):
    st = _st("external")
    with patch.object(W, "session_tools", return_value={"wp_tool": st}), \
            patch.object(W, "_run_tool", return_value={"ok": True, "data": {"ok": True, "id": 9}}) as run:
        out = W.call_tool_from_ui(db, chat.session, chat.user, "wp_tool", {"id": 9})
        assert out["status"] == "confirmation_required"
        assert out["action"]["risk_level"] == W.RISK_HIGH
        run.assert_not_called()
        done = W.confirm_action(db, chat.session, chat.user, out["action"]["id"])
        run.assert_called_once()
    assert done.status == "executed"
    with pytest.raises(W.WorkspaceError) as exc:
        W.reject_action(db, chat.session, chat.user, out["action"]["id"])
    assert exc.value.status_code == 409


def test_tool_no_concedida_se_deniega(db, chat):
    with patch.object(W, "session_tools", return_value={}):
        with pytest.raises(W.WorkspaceError) as exc:
            W.call_tool_from_ui(db, chat.session, chat.user, "wp_tool", {})
    assert exc.value.status_code == 403


def test_escritura_del_agente_en_chat_queda_pendiente_y_rechazo_avisa(db, chat):
    import json

    st = _st("write")
    content = W.defer_agent_write(db, chat.session, chat.user, "wp_tool", st.server, st.tool, {"a": 1})
    db.commit()
    payload = json.loads(content)
    assert payload["pendiente_confirmacion"] and payload["riesgo"] == W.RISK_MEDIUM
    assert W.defer_agent_write(db, chat.session, chat.user, "wp_tool", st.server, _st("read").tool, {}) is None
    W.reject_action(db, chat.session, chat.user, payload["id_accion"], "no toca")
    nota = db.query(ConversationMessage).filter(ConversationMessage.session_id == chat.session.id).all()
    assert len(nota) == 1 and "rechazada" in nota[0].content_html.lower()


def test_ticket_de_coedicion_firma_la_sala(db, chat):
    from jose import jwt

    from app.core.config import settings

    a = W.create_artifact(db, chat.session, title="Doc", content="x", author=W.user_actor(chat.user))
    db.commit()
    t = W.collab_ticket(db, chat.session, chat.user, str(a.id))
    claims = jwt.decode(t["token"], settings.COLLAB_SECRET or settings.JWT_SECRET, algorithms=["HS256"],
                        audience=W.COLLAB_AUDIENCE)
    assert claims["room"] == t["room"] == f"artifact-{a.id}" and claims["sub"] == str(chat.user.id)
    hoja = W.create_artifact(db, chat.session, title="Hoja", kind="sheet", author="agent")
    with pytest.raises(W.WorkspaceError):
        W.collab_ticket(db, chat.session, chat.user, str(hoja.id))


def test_office_en_blanco_callback_versiona_y_valida_firma(db, chat, monkeypatch):
    from jose import jwt

    from app.core.config import settings
    from app.models.conversation_file import ConversationFile
    from app.services import workspace_office as O

    monkeypatch.setattr(settings, "ONLYOFFICE_ENABLED", True)
    monkeypatch.setattr(settings, "ONLYOFFICE_PUBLIC_URL", "http://office.test")
    a = O.create_office_artifact(db, chat.session, author=W.user_actor(chat.user), kind="sheet", title="Ventas")
    db.commit()
    assert a.kind == "sheet" and a.file_id and a.title == "Ventas"
    cfg = O.editor_config(db, chat.session, chat.user, str(a.id))
    secret = settings.ONLYOFFICE_JWT_SECRET or settings.JWT_SECRET
    doc = cfg["config"]["document"]
    assert cfg["enabled"] and doc["fileType"] == "xlsx" and doc["key"] == f"{a.id}-v1"
    assert jwt.decode(cfg["config"]["token"], secret, algorithms=["HS256"])["documentType"] == "cell"
    t = doc["url"].split("?t=")[1]
    assert O.verify_cwp_token(t, str(a.id), "download")["tid"] == str(a.tenant_id)
    with pytest.raises(W.WorkspaceError):
        O.verify_cwp_token(t, str(a.id), "callback")

    body = {"token": jwt.encode({"status": 2, "key": f"{a.id}-v1", "url": "http://office.test/cache/x.xlsx",
                                 "users": [str(chat.user.id)]}, secret, algorithm="HS256")}
    assert O.handle_callback(db, a, body, None, downloader=lambda url: b"PK-nuevo") == {"error": 0}
    assert a.version == 2 and a.updated_by == f"user:{chat.user.id}"
    assert db.get(ConversationFile, a.file_id).size_bytes == len(b"PK-nuevo")
    with pytest.raises(W.WorkspaceError):
        O.handle_callback(db, a, {"token": jwt.encode({"status": 2, "key": "otro-v1"}, secret)}, None,
                          downloader=lambda url: b"x")
    with pytest.raises(W.WorkspaceError):
        O.handle_callback(db, a, {"status": 2, "key": f"{a.id}-v2"}, None, downloader=lambda url: b"x")
    with pytest.raises(W.WorkspaceError):
        O._download_saved("http://169.254.169.254/latest")


def test_office_desactivado_no_expone_config(db, chat):
    from app.services import workspace_office as O

    a = O.create_office_artifact(db, chat.session, author="agent", kind="document")
    db.commit()
    assert O.editor_config(db, chat.session, chat.user, str(a.id)) == {"enabled": False}
