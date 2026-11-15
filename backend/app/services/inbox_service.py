from datetime import datetime
import json
from typing import Iterator

from sqlalchemy.orm import Session, joinedload, object_session, selectinload

from app.models.agent import Agent, AgentMcpGrant
from app.models.audit_event import AuditEvent
from app.models.conversation import ConversationMessage, ConversationSession
from app.models.llm_usage import LlmUsageEvent
from app.models.inbox_item import InboxItem
from app.models.user import User
from app.services.inbox_helpers import (
    format_when_label,
    inbox_slug_for_session,
    new_correlation_id,
    routing_users_for_user,
    truncate_inbox_text,
    user_can_see_inbox_item,
)
from app.services.agent_chat_helpers import audit_start_label, build_welcome_html
from app.services.agent_chat_engine import iter_agent_chat_events, respond_agent_chat
from app.services.search_context_helpers import deserialize_search_ctx
from app.services.sonny import sonny_seed


def _message_out(msg: ConversationMessage) -> dict:
    return {
        "id": msg.id,
        "role": msg.role,
        "content_html": msg.content_html,
        "content_blocks": msg.content_blocks or [],
        "trace": msg.trace or [],
        "out_scope": msg.out_scope,
        "created_at": msg.created_at,
    }


def _session_out(session: ConversationSession) -> dict:
    from app.services.conversation_file_service import file_block, list_conversation_files

    agent = session.agent
    db = object_session(session)
    files = list_conversation_files(db, session) if db is not None else list(session.files or [])
    return {
        "id": session.id,
        "correlation_id": session.correlation_id,
        "agent_slug": agent.slug if agent else "",
        "agent_name": agent.name if agent else "",
        "agent_icon": agent.icon if agent else None,
        "agent_sonny": sonny_seed(agent),
        "status": session.status,
        "asset_ctx": session.asset_ctx,
        "search_ctx": session.search_ctx or None,
        "messages": [_message_out(m) for m in session.messages],
        "files": [file_block(item) for item in files],
    }


def _inbox_item_out(item: InboxItem) -> dict:
    agent = item.agent
    return {
        "id": item.id,
        "slug": item.slug,
        "item_type": item.item_type,
        "agent_slug": agent.slug if agent else None,
        "agent_name": agent.name if agent else None,
        "agent_icon": agent.icon if agent else None,
        "agent_sonny": sonny_seed(agent),
        "icon": item.icon,
        "icon_class": item.icon_class,
        "title": item.title,
        "description": item.description,
        "when_label": item.when_label,
        "correlation_id": item.correlation_id,
        "process_status": item.process_status,
        "resolved": item.resolved,
        "session_id": item.session_id,
        "run_id": item.run_id,
        "scope": item.scope,
    }


def list_visible_inbox(db: Session, user: User) -> tuple[list[InboxItem], dict]:
    items = (
        db.query(InboxItem)
        .options(joinedload(InboxItem.agent))
        .order_by(InboxItem.created_at.desc())
        .all()
    )
    visible = [i for i in items if user_can_see_inbox_item(i, user, db)]
    counts = {
        "total": len(visible),
        "proc": sum(1 for i in visible if i.item_type == "proc"),
        "res": sum(1 for i in visible if i.item_type == "res"),
        "approval": sum(1 for i in visible if i.item_type == "approval"),
        "input": sum(1 for i in visible if i.item_type == "input"),
    }
    return visible, counts


def get_session_for_user(db: Session, session_id: str, user: User) -> ConversationSession | None:
    return (
        db.query(ConversationSession)
        .options(
            joinedload(ConversationSession.agent)
            .selectinload(Agent.mcp_grants)
            .joinedload(AgentMcpGrant.mcp_server),
            selectinload(ConversationSession.messages),
        )
        .filter(ConversationSession.id == session_id, ConversationSession.user_id == user.id)
        .first()
    )


def get_inbox_item_for_session(db: Session, session_id: str) -> InboxItem | None:
    return db.query(InboxItem).filter(InboxItem.session_id == session_id).first()


def close_running_sessions_for_agent(
    db: Session,
    user: User,
    agent: Agent,
    *,
    except_session_id: str | None = None,
) -> None:
    query = db.query(ConversationSession).filter(
        ConversationSession.user_id == user.id,
        ConversationSession.agent_id == agent.id,
        ConversationSession.status == "running",
    )
    if except_session_id:
        query = query.filter(ConversationSession.id != except_session_id)

    for session in query.all():
        session.status = "complete"
        item = get_inbox_item_for_session(db, session.id)
        if item:
            item.process_status = "complete"
            item.resolved = True
            item.icon = "✓"
            item.when_label = format_when_label(datetime.utcnow())


def create_process_inbox_item(
    db: Session,
    session: ConversationSession,
    user: User,
    agent: Agent,
    user_text: str,
) -> InboxItem:
    short = truncate_inbox_text(user_text)
    now = datetime.utcnow()
    item = InboxItem(
        slug=inbox_slug_for_session(session.id),
        item_type="proc",
        agent_id=agent.id,
        icon="◉",
        icon_class="ii-proc",
        title=f"Consulta · {short}",
        description=f"Agente {agent.name} · en conversación",
        when_label=format_when_label(now),
        correlation_id=session.correlation_id,
        routing_users=routing_users_for_user(user, db),
        process_status="running",
        resolved=False,
        session_id=session.id,
        created_at=now,
    )
    db.add(item)
    return item


def update_process_inbox_item(
    db: Session,
    item: InboxItem,
    session: ConversationSession,
    agent: Agent,
    *,
    audit_detail: str | None = None,
) -> None:
    first_user = next((m.content_html for m in session.messages if m.role == "user"), "")
    short = truncate_inbox_text(first_user) if first_user else item.title.removeprefix("Consulta · ")

    detail = truncate_inbox_text(audit_detail or "—", max_len=80)
    item.title = f"Consulta · {short}"
    item.description = f"Agente {agent.name} · {detail}"
    item.when_label = format_when_label(datetime.utcnow())
    item.process_status = session.status
    item.icon = "◉" if session.status == "running" else "✓"
    item.resolved = session.status == "complete"


def create_session(
    db: Session,
    user: User,
    agent: Agent,
    *,
    correlation_id: str | None = None,
    status: str = "new",
    asset_ctx: str | None = None,
    welcome_html: str | None = None,
    extra_system_message: str | None = None,
) -> ConversationSession:
    close_running_sessions_for_agent(db, user, agent)
    session = ConversationSession(
        correlation_id=correlation_id or new_correlation_id(),
        user_id=user.id,
        agent_id=agent.id,
        status=status,
        asset_ctx=asset_ctx,
    )
    db.add(session)
    db.flush()

    db.add(
        ConversationMessage(
            session_id=session.id,
            role="agent",
            content_html=welcome_html or build_welcome_html(agent),
        )
    )
    if extra_system_message:
        db.add(
            ConversationMessage(
                session_id=session.id,
                role="system",
                content_html=extra_system_message,
            )
        )

    db.commit()
    db.refresh(session)
    return get_session_for_user(db, session.id, user)  # type: ignore[return-value]


def record_audit(
    db: Session,
    *,
    correlation_id: str,
    actor_type: str,
    actor_label: str,
    action: str,
    detail: str | None = None,
    result: str = "OK",
    session_id: str | None = None,
    user_id: str | None = None,
    agent_id: str | None = None,
) -> AuditEvent:
    event = AuditEvent(
        correlation_id=correlation_id,
        actor_type=actor_type,
        actor_label=actor_label,
        action=action,
        detail=detail,
        result=result,
        session_id=session_id,
        user_id=user_id,
        agent_id=agent_id,
    )
    db.add(event)
    return event


def _user_short_label(user: User) -> str:
    if user.first_name and user.last_name:
        last = user.last_name.replace(".", "").strip()
        return f"{user.first_name[0].upper()}. {last}"
    return user.display_name


def _sse_event(event_type: str, data: dict) -> str:
    payload = {"type": event_type, **data}
    return f"data: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def _prepare_user_message(
    db: Session,
    session: ConversationSession,
    user: User,
    trimmed: str,
    *,
    content_blocks: list | None = None,
) -> tuple[ConversationMessage, bool]:
    is_first_user = not any(m.role == "user" for m in session.messages)
    agent = session.agent

    user_msg = ConversationMessage(
        session_id=session.id,
        role="user",
        content_html=trimmed,
        content_blocks=content_blocks or [],
    )
    db.add(user_msg)

    if is_first_user:
        session.status = "running"
        if not get_inbox_item_for_session(db, session.id):
            create_process_inbox_item(db, session, user, agent, trimmed)
        record_audit(
            db,
            correlation_id=session.correlation_id,
            actor_type="user",
            actor_label=_user_short_label(user),
            action=audit_start_label(agent) if agent else "inició consulta",
            detail=trimmed[:80],
            result="OK",
            session_id=session.id,
            user_id=user.id,
            agent_id=session.agent_id,
        )

    # Se confirma antes de que el agente trabaje: si una tool hace rollback (bus, expedientes…),
    # el mensaje del usuario no se pierde y _finalize_agent_turn puede refrescarlo.
    db.commit()
    return user_msg, is_first_user


def _finalize_agent_turn(
    db: Session,
    session: ConversationSession,
    user: User,
    user_msg: ConversationMessage,
    result,
) -> tuple[ConversationMessage, ConversationSession]:
    agent = session.agent
    if result.clear_asset_ctx:
        session.asset_ctx = None
    elif result.asset_ctx:
        session.asset_ctx = result.asset_ctx
    if result.search_ctx is not None:
        session.search_ctx = result.search_ctx

    agent_msg = ConversationMessage(
        session_id=session.id,
        role="agent",
        content_html=result.content_html,
        content_blocks=result.content_blocks or [],
        trace=result.trace,
        out_scope=result.out_scope,
    )
    db.add(agent_msg)

    inbox_item = get_inbox_item_for_session(db, session.id)
    if inbox_item and agent:
        update_process_inbox_item(
            db,
            inbox_item,
            session,
            agent,
            audit_detail=result.audit_detail or (", ".join(result.trace) if result.trace else None),
        )

    record_audit(
        db,
        correlation_id=session.correlation_id,
        actor_type="agent",
        actor_label=agent.name if agent else "Agente",
        action=result.audit_action,
        detail=result.audit_detail or (", ".join(result.trace) if result.trace else "—"),
        result=result.audit_result,
        session_id=session.id,
        user_id=user.id,
        agent_id=session.agent_id,
    )

    session.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(user_msg)
    db.refresh(agent_msg)

    refreshed = get_session_for_user(db, session.id, user)
    assert refreshed is not None
    return agent_msg, refreshed


def _save_chat_uploads(
    db: Session,
    session: ConversationSession,
    user: User,
    uploads: list[dict] | None,
) -> list:
    from app.services.conversation_file_service import file_block, save_conversation_file

    blocks = []
    for item in uploads or []:
        filename = str(item.get("filename") or "fichero")
        content = item.get("content")
        if not content:
            continue
        cf = save_conversation_file(
            db,
            session,
            filename=filename,
            content=content,
            content_type=item.get("content_type"),
            origin="persona",
            uploaded_by=user.id,
        )
        blocks.append(file_block(cf))
    return blocks


def _chat_user_text(trimmed: str, file_blocks: list) -> str:
    if trimmed:
        return trimmed
    if file_blocks:
        names = ", ".join(str(b.get("nombre") or "fichero") for b in file_blocks)
        return f"Revisa los ficheros adjuntos: {names}"
    return ""


def iter_send_message_stream(
    db: Session,
    session: ConversationSession,
    user: User,
    text: str,
    files: list[dict] | None = None,
) -> Iterator[str]:
    file_blocks = _save_chat_uploads(db, session, user, files)
    trimmed = _chat_user_text(text.strip(), file_blocks)
    agent = session.agent
    user_msg, _ = _prepare_user_message(
        db, session, user, trimmed, content_blocks=file_blocks
    )
    yield _sse_event("user_saved", {"user_message": _message_out(user_msg)})

    result = None
    search_ctx = deserialize_search_ctx(session.search_ctx)
    for kind, payload in iter_agent_chat_events(
        db, trimmed, session.asset_ctx, session.messages, agent=agent,
        session_search_ctx=search_ctx,
        user=user,
        correlation_id=session.correlation_id,
        session_id=session.id,
        session=session,
    ):
        if kind == "result":
            result = payload
        elif isinstance(payload, dict):
            yield _sse_event(kind, payload)

    if result is None:
        yield _sse_event("error", {"message": "No se recibió respuesta del motor conversacional."})
        return

    agent_msg, refreshed = _finalize_agent_turn(db, session, user, user_msg, result)
    yield _sse_event(
        "done",
        {
            "user_message": _message_out(user_msg),
            "agent_message": _message_out(agent_msg),
            "session": _session_out(refreshed),
            "usage": _chat_usage(db, session, user_msg),
        },
    )


def _chat_usage(db: Session, session: ConversationSession, user_msg=None) -> dict:
    """Tokens del último turno, de la sesión (conversación) y acumulados del agente."""
    from sqlalchemy import func

    cols = (
        func.coalesce(func.sum(LlmUsageEvent.prompt_tokens), 0),
        func.coalesce(func.sum(LlmUsageEvent.completion_tokens), 0),
        func.coalesce(func.sum(LlmUsageEvent.total_tokens), 0),
        func.coalesce(func.sum(LlmUsageEvent.estimated_cost), 0),
    )
    base = db.query(*cols).filter(LlmUsageEvent.conversation_id == session.id)
    total = base.one()
    turn = (
        base.filter(LlmUsageEvent.created_at >= user_msg.created_at).one()
        if getattr(user_msg, "created_at", None)
        else (0, 0, 0, 0)
    )
    # Acumulado del agente en la empresa/departamento actual (todas las sesiones y usuarios,
    # chats y ejecuciones). El RLS de llm_usage_events ya limita a la empresa y departamento.
    agent_total = db.query(*cols).filter(LlmUsageEvent.agent_id == session.agent_id).one()
    currency_row = (
        db.query(LlmUsageEvent.currency)
        .filter(LlmUsageEvent.conversation_id == session.id, LlmUsageEvent.currency.isnot(None))
        .order_by(LlmUsageEvent.created_at.desc())
        .first()
    )
    cur = currency_row[0] if currency_row else "USD"

    def pack(row):
        return {
            "prompt_tokens": int(row[0] or 0),
            "completion_tokens": int(row[1] or 0),
            "total_tokens": int(row[2] or 0),
            "estimated_cost": float(row[3] or 0),
        }

    return {"turno": pack(turn), "total": pack(total), "agente": pack(agent_total), "moneda": cur}


def chat_usage(db: Session, session: ConversationSession) -> dict:
    """Consumo de tokens de una sesión de chat (sin turno en curso)."""
    return _chat_usage(db, session)


def send_message(
    db: Session,
    session: ConversationSession,
    user: User,
    text: str,
    files: list[dict] | None = None,
) -> tuple[ConversationMessage, ConversationMessage, ConversationSession]:
    file_blocks = _save_chat_uploads(db, session, user, files)
    trimmed = _chat_user_text(text.strip(), file_blocks)
    agent = session.agent
    user_msg, _ = _prepare_user_message(
        db, session, user, trimmed, content_blocks=file_blocks
    )
    result = respond_agent_chat(
        db,
        trimmed,
        session.asset_ctx,
        session.messages,
        agent=agent,
        session_search_ctx=deserialize_search_ctx(session.search_ctx),
        user=user,
        correlation_id=session.correlation_id,
        session_id=session.id,
        session=session,
    )
    agent_msg, refreshed = _finalize_agent_turn(db, session, user, user_msg, result)
    return user_msg, agent_msg, refreshed
