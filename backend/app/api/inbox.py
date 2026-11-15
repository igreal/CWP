from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_page_view, verify_csrf
from app.core.logger import get_logger
from app.models.agent import Agent
from app.services.agent_catalog_service import STATUS_ARCHIVED
from app.models.audit_event import AuditEvent
from app.models.inbox_item import InboxItem
from app.models.user import User
from app.schemas.inbox import (
    ConsultableAgentOut,
    CreateSessionIn,
    InboxSummaryOut,
    SendMessageIn,
    SendMessageOut,
    SessionOut,
)
from app.services.inbox_helpers import agent_accessible_by_user
from app.services.inbox_service import (
    _inbox_item_out,
    _message_out,
    _session_out,
    _sse_event,
    create_session,
    get_session_for_user,
    iter_send_message_stream,
    list_visible_inbox,
    send_message,
)
from app.services.agent_chat_helpers import build_suggestions, build_welcome_html
from app.services.agent_run_engine import agent_is_executable

router = APIRouter()
logger = get_logger(__name__)
_MAX_CHAT_FILES = 10


async def _read_chat_payload(request: Request) -> tuple[str, list[dict]]:
    """Acepta JSON `{text}` o multipart `text` + `files` (mismo contrato que ciclos)."""
    content_type = (request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in content_type:
        form = await request.form()
        text = str(form.get("text") or "")
        uploads: list[dict] = []
        for item in form.getlist("files"):
            filename = getattr(item, "filename", None)
            if not filename:
                continue
            raw = await item.read()
            if len(raw) > settings.RUN_FILES_MAX_BYTES:
                mb = settings.RUN_FILES_MAX_BYTES // (1024 * 1024)
                raise HTTPException(
                    status_code=422,
                    detail=f"El fichero supera el tamaño máximo ({mb} MB)",
                )
            if not raw:
                raise HTTPException(status_code=422, detail="El fichero está vacío")
            uploads.append(
                {
                    "filename": filename,
                    "content_type": getattr(item, "content_type", None),
                    "content": raw,
                }
            )
        if len(uploads) > _MAX_CHAT_FILES:
            raise HTTPException(
                status_code=422,
                detail=f"Como máximo {_MAX_CHAT_FILES} ficheros por mensaje",
            )
        return text, uploads

    try:
        raw_body = await request.json()
        body = SendMessageIn.model_validate(raw_body)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Cuerpo JSON inválido") from exc
    return body.text, []


def _require_chat_payload(text: str, uploads: list[dict]) -> None:
    if not text.strip() and not uploads:
        raise HTTPException(status_code=422, detail="Escribe un mensaje o adjunta un fichero")

def _require_inbox_user(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    from app.core.dependencies import _is_platform_superadmin
    from app.core.page_permissions import role_has_page_access
    from app.core.dependencies import _user_permission_names

    if _is_platform_superadmin(db, current_user):
        return current_user
    names = _user_permission_names(db, current_user)
    if not role_has_page_access(names, "inbox"):
        raise HTTPException(status_code=403, detail="No tienes permiso para ver esta sección")
    return current_user


def _require_inbox_csrf(
    current_user: User = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> User:
    return _require_inbox_user(current_user, db)


@router.get("/summary", response_model=InboxSummaryOut)
def inbox_summary(
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_user),
):
    items, counts = list_visible_inbox(db, user)
    return InboxSummaryOut(
        items=[_inbox_item_out(i) for i in items],
        counts=counts,
    )


@router.get("/agents", response_model=list[ConsultableAgentOut])
def consultable_agents(
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_user),
):
    agents = (
        db.query(Agent)
        .filter(Agent.enabled == True, Agent.status != STATUS_ARCHIVED)  # noqa: E712
        .order_by(Agent.name)
        .all()
    )
    out: list[ConsultableAgentOut] = []
    for agent in agents:
        if not agent_accessible_by_user(agent, user, db):
            continue
        out.append(
            ConsultableAgentOut(
                slug=agent.slug,
                name=agent.name,
                icon=agent.icon,
                mode=agent.mode,
                welcome_html=build_welcome_html(agent),
                suggestions=build_suggestions(agent),
                executable=agent_is_executable(agent),
            )
        )
    return out


@router.post("/sessions", response_model=SessionOut)
def create_chat_session(
    body: CreateSessionIn,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_csrf),
):
    agent = db.query(Agent).filter(Agent.slug == body.agent_slug).first()
    if not agent or not agent_accessible_by_user(agent, user, db):
        raise HTTPException(status_code=404, detail="Agente no disponible")

    correlation_id = None
    status = "new"
    asset_ctx = None
    extra_system = None

    if body.inbox_item_slug:
        item = (
            db.query(InboxItem)
            .options(joinedload(InboxItem.agent))
            .filter(InboxItem.slug == body.inbox_item_slug)
            .first()
        )
        if not item:
            raise HTTPException(status_code=404, detail="Elemento de inbox no encontrado")
        from app.services.inbox_helpers import user_can_see_inbox_item

        if not user_can_see_inbox_item(item, user, db):
            raise HTTPException(status_code=403, detail="Sin acceso a este elemento")

        if item.session_id:
            existing = get_session_for_user(db, item.session_id, user)
            if existing:
                return SessionOut(**_session_out(existing))

        correlation_id = item.correlation_id
        status = item.process_status or "complete"
        if item.slug == "npl-demo":
            asset_ctx = "796-404 · Madrid (28001)"
            extra_system = "Sesión demo reabierta · activo 796-404 en contexto"

    session = create_session(
        db,
        user,
        agent,
        correlation_id=correlation_id,
        status=status,
        asset_ctx=asset_ctx,
        extra_system_message=extra_system,
    )

    if body.inbox_item_slug:
        item = db.query(InboxItem).filter(InboxItem.slug == body.inbox_item_slug).first()
        if item and not item.session_id:
            item.session_id = session.id
            db.commit()

    return SessionOut(**_session_out(session))


@router.get("/sessions/{session_id}", response_model=SessionOut)
def get_chat_session(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_user),
):
    session = get_session_for_user(db, session_id, user)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    return SessionOut(**_session_out(session))


@router.get("/sessions/{session_id}/usage")
def get_chat_session_usage(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_user),
):
    """Tokens consumidos: en esta sesión y en total por el agente."""
    from app.services.inbox_service import chat_usage

    session = get_session_for_user(db, session_id, user)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    return chat_usage(db, session)


@router.post("/sessions/{session_id}/messages", response_model=SendMessageOut)
async def post_chat_message(
    session_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_csrf),
):
    session = get_session_for_user(db, session_id, user)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")

    text, uploads = await _read_chat_payload(request)
    _require_chat_payload(text, uploads)

    try:
        user_msg, agent_msg, refreshed = send_message(
            db, session, user, text, files=uploads
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return SendMessageOut(
        user_message=_message_out(user_msg),
        agent_message=_message_out(agent_msg),
        session=SessionOut(**_session_out(refreshed)),
    )


@router.post("/sessions/{session_id}/messages/stream")
async def post_chat_message_stream(
    session_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_csrf),
):
    """SSE: JSON o multipart. La sesión SQLAlchemy permanece abierta hasta cerrar el stream."""
    session = get_session_for_user(db, session_id, user)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")

    text, uploads = await _read_chat_payload(request)
    _require_chat_payload(text, uploads)

    def event_generator():
        try:
            yield from iter_send_message_stream(db, session, user, text, files=uploads)
        except Exception as exc:
            logger.warning("Fallo en stream de chat", exc_info=exc)
            yield _sse_event("error", {"message": str(exc)[:200]})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/sessions/{session_id}/files/{file_id}/download")
def download_chat_file(
    session_id: str,
    file_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_inbox_user),
):
    from app.services.conversation_file_service import (
        get_conversation_file,
        load_conversation_file_content,
    )
    from app.services.run_file_storage import RunFileStorageError

    session = get_session_for_user(db, session_id, user)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    cf = get_conversation_file(db, session, file_id)
    if cf is None:
        raise HTTPException(status_code=404, detail="Fichero no encontrado")
    if not cf.storage_ref:
        raise HTTPException(status_code=410, detail="Este fichero no custodia binario")
    try:
        content = load_conversation_file_content(cf)
    except RunFileStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    ascii_name = cf.filename.encode("ascii", "replace").decode("ascii").replace('"', "")
    disposition = f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(cf.filename)}"
    return Response(
        content=content,
        media_type=cf.content_type or "application/octet-stream",
        headers={"Content-Disposition": disposition},
    )