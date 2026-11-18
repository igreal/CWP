"""Tests de actividad reciente del inbox (helpers y persistencia básica)."""
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, Base, engine
from app.core.security import get_password_hash
from app.models.agent import Agent
from app.models.conversation import ConversationSession
from app.models.inbox_item import InboxItem
from app.models.user import User
from app.services.inbox_helpers import (
    DEMO_INBOX_SLUGS,
    format_when_label,
    inbox_slug_for_session,
    truncate_inbox_text,
    user_can_see_inbox_item,
)
from app.services.inbox_service import (
    create_process_inbox_item,
    get_inbox_item_for_session,
    update_process_inbox_item,
)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def test_truncate_inbox_text():
    assert truncate_inbox_text("  hola   mundo  ") == "hola mundo"
    long = "a" * 60
    assert truncate_inbox_text(long).endswith("…")
    assert len(truncate_inbox_text(long)) == 48


def test_format_when_label():
    assert format_when_label(datetime.utcnow()) == "ahora"
    earlier = datetime.utcnow() - timedelta(hours=2)
    assert format_when_label(earlier).startswith("hoy ")
    yesterday = datetime.utcnow() - timedelta(days=1)
    assert format_when_label(yesterday) == "ayer"


def test_inbox_slug_for_session():
    sid = "12345678-abcd-efgh-ijkl-1234567890ab"
    assert inbox_slug_for_session(sid) == f"proc-{sid}"


def test_create_and_update_process_inbox_item(db: Session):
    tag = uuid4().hex[:8]
    user = User(
        email=f"inbox.test.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Inbox",
        last_name="Test",
        is_active=True,
        is_verified=True,
    )
    agent = Agent(
        slug=f"test_inbox_agent_{tag}",
        name="Agente Test",
        enabled=True,
        mode="chat",
        routing_users=[],
    )
    db.add_all([user, agent])
    db.flush()

    session = ConversationSession(
        correlation_id=f"krl-test-{tag}",
        user_id=user.id,
        agent_id=agent.id,
        status="running",
    )
    db.add(session)
    db.flush()

    item = create_process_inbox_item(db, session, user, agent, "Estado del activo 796-404")
    db.commit()

    assert item.slug == inbox_slug_for_session(session.id)
    assert item.session_id == session.id
    assert item.item_type == "proc"
    assert "796-404" in item.title
    assert item.process_status == "running"
    assert user_can_see_inbox_item(item, user, db)

    update_process_inbox_item(
        db,
        item,
        session,
        agent,
        audit_detail="consulta · estado activo",
    )
    db.commit()

    assert "estado activo" in (item.description or "")
    assert item.icon == "◉"
    assert get_inbox_item_for_session(db, session.id) is not None


def test_demo_inbox_fixtures_hidden_from_other_users(db: Session):
    tag = uuid4().hex[:8]
    admin = User(
        email=f"admin.test.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Admin",
        last_name="Test",
        is_active=True,
        is_verified=True,
        is_superadmin=True,
    )
    demo_user = User(
        email=f"isabel.garcia.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Isabel",
        last_name="Garcia",
        is_active=True,
        is_verified=True,
    )
    agent = Agent(
        slug=f"test_demo_agent_{tag}",
        name="Consulta de activos",
        enabled=True,
        mode="chat",
        routing_users=["isabel"],
    )
    db.add_all([admin, demo_user, agent])
    db.flush()

    demo_item = InboxItem(
        slug=f"npl-demo-{tag}",
        item_type="proc",
        agent_id=agent.id,
        title="Consulta activo 796-404 · demo",
        correlation_id=f"krl-demo-fixture-{tag}",
        routing_users=["isabel", "jorge"],
    )
    db.add(demo_item)
    db.commit()

    assert "npl-demo" in DEMO_INBOX_SLUGS
    demo_item.slug = "npl-demo"
    assert user_can_see_inbox_item(demo_item, demo_user, db) is True
    assert user_can_see_inbox_item(demo_item, admin, db) is False


def test_session_inbox_items_are_personal_not_shared_via_admin_routing(db: Session):
    tag = uuid4().hex[:8]
    owner = User(
        email=f"owner.admin.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Owner",
        last_name="Admin",
        is_active=True,
        is_verified=True,
        is_superadmin=True,
    )
    other_admin = User(
        email=f"other.admin.{tag}@example.com",
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="Other",
        last_name="Admin",
        is_active=True,
        is_verified=True,
        is_superadmin=True,
    )
    agent = Agent(
        slug=f"test_personal_inbox_agent_{tag}",
        name="Agente Test",
        enabled=True,
        mode="chat",
        routing_users=[],
    )
    db.add_all([owner, other_admin, agent])
    db.flush()

    session = ConversationSession(
        correlation_id=f"krl-test-personal-{tag}",
        user_id=owner.id,
        agent_id=agent.id,
        status="complete",
    )
    db.add(session)
    db.flush()

    item = create_process_inbox_item(db, session, owner, agent, "Consulta privada del owner")
    db.commit()

    assert user_can_see_inbox_item(item, owner, db) is True
    assert user_can_see_inbox_item(item, other_admin, db) is False
