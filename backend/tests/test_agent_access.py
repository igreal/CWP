"""Permisos use/edit por agente."""
from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.permissions_catalog import ensure_permissions_catalog
from app.core.security import get_password_hash
from app.core.system_role_permissions import ensure_system_roles_permissions
from app.models.agent import Agent
from app.models.role import Role
from app.models.user import User
from app.services.agent_access_service import (
    LEVEL_EDIT,
    LEVEL_USE,
    grant_user,
    replace_access,
    user_can_edit_agent,
    user_can_use_agent,
)
from app.services.inbox_helpers import agent_accessible_by_user


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_permissions_catalog(db)
        ensure_system_roles_permissions(db)
        db.commit()
    finally:
        db.close()


@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def _user(db: Session, email: str, role_name: str) -> User:
    role = db.query(Role).filter(Role.name == role_name).first()
    user = User(
        email=email,
        hashed_password=get_password_hash("DemoValid1!"),
        first_name="T",
        last_name="U",
        role_id=role.id if role else None,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def test_new_agent_requires_grant_or_platform_admin(db: Session):
    tag = uuid4().hex[:8]
    agent = Agent(slug=f"acc_new_{tag}", name="Nuevo", enabled=True)
    db.add(agent)
    db.flush()
    op = _user(db, f"op.acc.{tag}@example.com", "operador")
    admin = _user(db, f"adm.acc.{tag}@example.com", "admin")
    su = _user(db, f"su.acc.{tag}@example.com", "super_admin")
    assert user_can_use_agent(db, agent, op) is False
    assert user_can_use_agent(db, agent, admin) is True
    assert user_can_use_agent(db, agent, su) is True
    assert agent_accessible_by_user(agent, op, db) is False
    assert user_can_edit_agent(db, agent, admin) is True


def test_role_grant_use_and_user_edit(db: Session):
    tag = uuid4().hex[:8]
    agent = Agent(slug=f"acc_grant_{tag}", name="Con grants", enabled=True)
    db.add(agent)
    db.flush()
    op_role = db.query(Role).filter(Role.name == "operador").first()
    replace_access(
        db,
        agent,
        [{"principal_type": "role", "principal_id": op_role.id, "level": LEVEL_USE}],
    )
    op = _user(db, f"op2.acc.{tag}@example.com", "operador")
    assert user_can_use_agent(db, agent, op) is True
    assert user_can_edit_agent(db, agent, op) is False
    grant_user(db, agent, op, LEVEL_EDIT)
    db.flush()
    assert user_can_edit_agent(db, agent, op) is True
