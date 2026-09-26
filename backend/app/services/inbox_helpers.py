"""Utilidades inbox: routing por usuario y correlación."""
from __future__ import annotations

import re
import secrets
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.dependencies import _is_platform_admin
from app.models.agent import Agent
from app.models.conversation import ConversationSession
from app.models.inbox_item import InboxItem
from app.models.user import User

# Claves de routing explícitas por email (opcional). Sin entrada, la clave es
# «admin» para administradores o la primera parte del email (isabel.garcia → isabel).
ROUTING_KEY_BY_EMAIL: dict[str, str] = {}

# Fixtures de demo (seed_inbox_demo); no forman parte del historial personal.
DEMO_INBOX_SLUGS: frozenset[str] = frozenset({"npl-demo", "npl-readme"})
DEMO_AUDIT_CORRELATION_IDS: frozenset[str] = frozenset({"krl-2026-0618-0041", "krl-npl-init"})


def routing_key_for_user(user: User, db: Session) -> str | None:
    email = (user.email or "").lower()
    if email in ROUTING_KEY_BY_EMAIL:
        return ROUTING_KEY_BY_EMAIL[email]
    if _is_platform_admin(db, user):
        return "admin"
    local = email.split("@")[0]
    return local.split(".")[0] if local else None


def _matches_inbox_routing(item: InboxItem, user: User, db: Session) -> bool:
    key = routing_key_for_user(user, db)
    if not key:
        return False
    routing = item.routing_users or []
    return key in routing


def user_can_see_inbox_item(item: InboxItem, user: User, db: Session) -> bool:
    # Mi inbox es personal: los fixtures de demo solo los ven sus personas enrutadas.
    if item.slug in DEMO_INBOX_SLUGS:
        return _matches_inbox_routing(item, user, db)

    if item.session_id:
        owner_id = (
            db.query(ConversationSession.user_id)
            .filter(ConversationSession.id == item.session_id)
            .scalar()
        )
        # Consultas reales: solo el usuario que abrió la sesión.
        return owner_id == user.id

    # Registros del sistema sin sesión: visibilidad por routing legacy.
    return _matches_inbox_routing(item, user, db)


def truncate_inbox_text(text: str, max_len: int = 48) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


def format_when_label(dt: datetime | None = None) -> str:
    dt = dt or datetime.utcnow()
    now = datetime.utcnow()
    diff_s = (now - dt).total_seconds()
    if diff_s < 120:
        return "ahora"
    if dt.date() == now.date():
        return f"hoy {dt.hour:02d}:{dt.minute:02d}"
    if (now.date() - dt.date()).days == 1:
        return "ayer"
    return f"{dt.day:02d}/{dt.month:02d}"


def inbox_slug_for_session(session_id: str) -> str:
    return f"proc-{session_id}"


def routing_users_for_user(user: User, db: Session) -> list[str]:
    key = routing_key_for_user(user, db)
    return [key] if key else []


def new_correlation_id() -> str:
    now = datetime.utcnow()
    suffix = secrets.token_hex(2)
    return (
        f"krl-{now.year}-{now.month:02d}{now.day:02d}-"
        f"{now.hour:02d}{now.minute:02d}{now.second:02d}-{suffix}"
    )


def agent_accessible_by_user(agent: Agent, user: User, db: Session) -> bool:
    from app.services.agent_access_service import user_can_use_agent

    return user_can_use_agent(db, agent, user)
