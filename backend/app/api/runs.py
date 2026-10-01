"""API del motor de ejecución de ciclos: lanzar, consultar, aportar datos, aprobar, ficheros, tick."""
import json
import re
from urllib.parse import quote

from collections.abc import Callable, Iterator

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.dependencies import get_current_user, is_platform_admin, verify_csrf
from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.agent_run import AgentRun
from app.models.inbox_item import InboxItem
from app.models.user import User
from app.schemas.runs import (
    ProvideInputsIn,
    ResolveApprovalIn,
    RunDetailOut,
    RunFileOut,
    RunOut,
    TickOut,
)
from app.services.agent_run_engine import RunBusyError, RunStateError, agent_is_executable
from app.services.agent_run_service import (
    abort_run,
    confirm_close,
    create_run,
    get_approval,
    get_run,
    iter_provide_inputs,
    iter_resolve_approval,
    iter_resume_run,
    iter_retry_run,
    iter_send_user_message,
    list_runs_for_agent,
    pause_run,
    provide_inputs,
    resolve_approval,
    resume_run,
    retry_run,
    run_detail_out,
    run_out,
    send_user_message,
    wake_due_runs,
)
from app.services.inbox_service import _sse_event
from app.services.inbox_helpers import agent_accessible_by_user, routing_key_for_user
from app.services.run_file_service import (
    file_ref,
    get_run_file,
    load_run_file_content,
    run_file_out,
    save_run_file,
)
from app.services.run_file_storage import RunFileStorageError
from app.services.run_trace_service import (
    TraceNotFoundError,
    render_run_trace_txt,
    trace_content_disposition,
    trace_download_filename,
)

router = APIRouter()
logger = get_logger(__name__)


def _require_run_user(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    from app.api.inbox import _require_inbox_user

    return _require_inbox_user(current_user, db)


def _require_run_csrf(
    current_user: User = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> User:
    return _require_run_user(current_user, db)


def _get_run_or_404(db: Session, run_id: str) -> AgentRun:
    run = get_run(db, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Ejecución no encontrada")
    return run


def _user_routed_in_run(db: Session, run: AgentRun, user: User) -> bool:
    key = routing_key_for_user(user, db)
    if not key:
        return False
    items = db.query(InboxItem).filter(InboxItem.run_id == run.id).all()
    return any(key in (item.routing_users or []) for item in items)


def _user_can_see_run(db: Session, run: AgentRun, user: User) -> bool:
    if run.created_by == user.id or is_platform_admin(db, user):
        return True
    return _user_routed_in_run(db, run, user)


def _require_visible_run(db: Session, run_id: str, user: User) -> AgentRun:
    run = _get_run_or_404(db, run_id)
    if not _user_can_see_run(db, run, user):
        raise HTTPException(status_code=403, detail="Sin acceso a esta ejecución")
    return run


def _handle_state_errors(exc: Exception) -> None:
    if isinstance(exc, RunBusyError):
        raise HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, RunStateError):
        raise HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=422, detail=str(exc))
    raise exc


_CONTEXT_KEY_RE = re.compile(r"^[a-zA-Z0-9_\-]{1,80}$")


def _stream_run_events(
    events_factory: Callable[[Session], Iterator[tuple[str, object]]],
) -> StreamingResponse:
    """Ejecuta el trabajo del ciclo dentro del generador SSE con una sesión propia.

    FastAPI (≥0.106) cierra las dependencias con ``yield`` en cuanto el handler
    devuelve la respuesta: la sesión del request ya está cerrada cuando este
    generador corre, y sus objetos quedan detached (los cambios sobre el run se
    perderían en silencio). Por eso el generador abre su sesión y la factoría
    recarga las entidades en ella.
    """

    def generate():
        session = SessionLocal()
        try:
            # Comentario SSE: abre el canal para que proxy/navegador no buffericen.
            yield ": stream-open\n\n"
            result = None
            for kind, payload in events_factory(session):
                if kind == "result":
                    result = payload
                    continue
                if kind == "keepalive":
                    # Comentario SSE: algunos proxies solo renuevan el idle
                    # timeout si llega cualquier byte, no solo `data:`.
                    yield ": keepalive\n\n"
                if isinstance(payload, dict):
                    yield _sse_event(kind, payload)
            if result is not None:
                yield _sse_event("done", {"run": run_detail_out(session, result)})
            else:
                yield _sse_event("error", {"message": "El ciclo terminó sin resultado."})
        except (RunBusyError, RunStateError, ValueError) as exc:
            yield _sse_event("error", {"message": str(exc)})
        except Exception as exc:
            logger.warning("Fallo en stream de ciclo", exc_info=exc)
            yield _sse_event("error", {"message": str(exc)[:200]})
        finally:
            session.close()

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _read_upload(upload: UploadFile) -> bytes:
    """Lee el fichero subido con el tope aplicado durante la lectura."""
    content = upload.file.read(settings.RUN_FILES_MAX_BYTES + 1)
    if len(content) > settings.RUN_FILES_MAX_BYTES:
        mb = settings.RUN_FILES_MAX_BYTES // (1024 * 1024)
        raise HTTPException(status_code=422, detail=f"El fichero supera el tamaño máximo ({mb} MB)")
    return content


def _stream_entities(session: Session, run_id: str, user_id) -> tuple[AgentRun, User]:
    """Recarga run y usuario en la sesión propia del stream (la del request ya se cerró)."""
    run = get_run(session, run_id)
    if run is None:
        raise RunStateError("Ejecución no encontrada")
    fresh_user = session.get(User, user_id)
    if fresh_user is None:
        raise RunStateError("Usuario no encontrado")
    return run, fresh_user


def _validated_context_key(key: str) -> str:
    key = (key or "").strip()
    if not _CONTEXT_KEY_RE.match(key):
        raise HTTPException(
            status_code=422,
            detail="Clave de contexto inválida: usa letras, números, guiones o guion bajo (máx. 80)",
        )
    return key


@router.post("/agents/{slug}/runs", response_model=RunDetailOut)
def launch_run(
    slug: str,
    message: str | None = Form(default=None, max_length=2000),
    initial_inputs: str | None = Form(default=None, description="JSON con los datos iniciales"),
    dry_run: bool = Form(default=False),
    file_keys: str | None = Form(default=None, description="JSON: lista de claves, una por fichero"),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    """Lanza un ciclo (multipart): datos iniciales y, opcionalmente, ficheros adjuntos
    cuya referencia entra al contexto bajo la clave indicada en file_keys."""
    agent = db.query(Agent).filter(Agent.slug == slug).first()
    if not agent or not agent.enabled or not agent_accessible_by_user(agent, user, db):
        raise HTTPException(status_code=404, detail="Agente no disponible")
    if not agent_is_executable(agent):
        raise HTTPException(status_code=409, detail="Este agente no tiene el modo de ejecución activado")

    inputs_dict = None
    if initial_inputs:
        try:
            inputs_dict = json.loads(initial_inputs)
        except json.JSONDecodeError:
            raise HTTPException(status_code=422, detail="initial_inputs no es JSON válido")
        if not isinstance(inputs_dict, dict):
            raise HTTPException(status_code=422, detail="initial_inputs debe ser un objeto JSON")

    uploads = [f for f in (files or []) if f and f.filename]
    keys: list[str] = []
    if uploads:
        try:
            keys = json.loads(file_keys or "[]")
        except json.JSONDecodeError:
            raise HTTPException(status_code=422, detail="file_keys no es JSON válido")
        if not isinstance(keys, list) or len(keys) != len(uploads):
            raise HTTPException(status_code=422, detail="file_keys debe ser una lista con una clave por fichero")
        keys = [_validated_context_key(str(k)) for k in keys]
        if len(set(keys)) != len(keys):
            raise HTTPException(status_code=422, detail="Las claves de los ficheros no pueden repetirse")

    initial_files = [
        {
            "key": key,
            "filename": upload.filename,
            "content_type": upload.content_type,
            "content": _read_upload(upload),
        }
        for key, upload in zip(keys, uploads)
    ]

    try:
        run = create_run(
            db, agent, user,
            initial_inputs=inputs_dict,
            message=message,
            dry_run=dry_run,
            initial_files=initial_files,
        )
    except (RunBusyError, RunStateError, ValueError) as exc:
        _handle_state_errors(exc)
    except RunFileStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return RunDetailOut(**run_detail_out(db, run))


@router.get("/agents/{slug}/runs", response_model=list[RunOut])
def list_agent_runs(
    slug: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_user),
):
    agent = db.query(Agent).filter(Agent.slug == slug).first()
    if not agent or not agent_accessible_by_user(agent, user, db):
        raise HTTPException(status_code=404, detail="Agente no disponible")
    runs = [r for r in list_runs_for_agent(db, agent) if _user_can_see_run(db, r, user)]
    return [RunOut(**run_out(r)) for r in runs]


@router.get("/runs/{run_id}", response_model=RunDetailOut)
def get_run_detail(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_user),
):
    run = _require_visible_run(db, run_id, user)
    return RunDetailOut(**run_detail_out(db, run))


@router.get("/runs/{run_id}/trace/download")
def download_run_trace(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """TXT de depuración: prompt, hilo LLM, tools, snapshot. Solo administradores."""
    if not is_platform_admin(db, user):
        raise HTTPException(status_code=403, detail="Solo administradores pueden descargar la trazabilidad")
    run = _get_run_or_404(db, run_id)
    try:
        text = render_run_trace_txt(db, run)
    except TraceNotFoundError:
        raise HTTPException(status_code=404, detail="Aún no hay trazabilidad de este ciclo")
    except RunFileStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    filename = trace_download_filename(run)
    return Response(
        content=text.encode("utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": trace_content_disposition(filename)},
    )


@router.post("/runs/{run_id}/inputs", response_model=RunDetailOut)
def post_run_inputs(
    run_id: str,
    body: ProvideInputsIn,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    run = _get_run_or_404(db, run_id)
    if not (
        run.created_by == user.id
        or is_platform_admin(db, user)
        or _user_routed_in_run(db, run, user)
    ):
        raise HTTPException(status_code=403, detail="No eres destinatario de esta petición de datos")
    try:
        run = provide_inputs(db, run, user, body.values)
    except (RunBusyError, RunStateError, ValueError) as exc:
        _handle_state_errors(exc)
    return RunDetailOut(**run_detail_out(db, run))


@router.post("/runs/{run_id}/inputs/stream")
def post_run_inputs_stream(
    run_id: str,
    body: ProvideInputsIn,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    run = _get_run_or_404(db, run_id)
    if not (
        run.created_by == user.id
        or is_platform_admin(db, user)
        or _user_routed_in_run(db, run, user)
    ):
        raise HTTPException(status_code=403, detail="No eres destinatario de esta petición de datos")
    user_id = user.id

    def events(session: Session) -> Iterator[tuple[str, object]]:
        fresh_run, fresh_user = _stream_entities(session, run_id, user_id)
        return iter_provide_inputs(session, fresh_run, fresh_user, body.values)

    return _stream_run_events(events)


@router.post("/runs/{run_id}/approvals/{approval_id}", response_model=RunDetailOut)
def post_run_approval(
    run_id: str,
    approval_id: str,
    body: ResolveApprovalIn,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    run = _get_run_or_404(db, run_id)
    approval = get_approval(db, run, approval_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Aprobación no encontrada")
    key = routing_key_for_user(user, db)
    if not is_platform_admin(db, user) and (not key or key not in (approval.requested_to or [])):
        raise HTTPException(status_code=403, detail="No eres destinatario de esta aprobación")
    try:
        run = resolve_approval(
            db, run, approval, user,
            verdict=body.verdict, payload=body.payload, comment=body.comment,
        )
    except (RunBusyError, RunStateError, ValueError) as exc:
        _handle_state_errors(exc)
    return RunDetailOut(**run_detail_out(db, run))


@router.post("/runs/{run_id}/approvals/{approval_id}/stream")
def post_run_approval_stream(
    run_id: str,
    approval_id: str,
    body: ResolveApprovalIn,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    run = _get_run_or_404(db, run_id)
    approval = get_approval(db, run, approval_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Aprobación no encontrada")
    key = routing_key_for_user(user, db)
    if not is_platform_admin(db, user) and (not key or key not in (approval.requested_to or [])):
        raise HTTPException(status_code=403, detail="No eres destinatario de esta aprobación")
    user_id = user.id

    def events(session: Session) -> Iterator[tuple[str, object]]:
        fresh_run, fresh_user = _stream_entities(session, run_id, user_id)
        fresh_approval = get_approval(session, fresh_run, approval_id)
        if fresh_approval is None:
            raise RunStateError("Aprobación no encontrada")
        return iter_resolve_approval(
            session, fresh_run, fresh_approval, fresh_user,
            verdict=body.verdict, payload=body.payload, comment=body.comment,
        )

    return _stream_run_events(events)


@router.post("/runs/{run_id}/files", response_model=RunFileOut)
def upload_run_file(
    run_id: str,
    file: UploadFile = File(...),
    context_key: str | None = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    """Sube una aportación al ciclo. Devuelve la referencia (id + sha256); para
    responder a una petición de datos tipo fichero, aporta luego esa referencia
    como valor de la clave en POST /runs/{id}/inputs."""
    run = _get_run_or_404(db, run_id)
    if not (
        run.created_by == user.id
        or is_platform_admin(db, user)
        or _user_routed_in_run(db, run, user)
    ):
        raise HTTPException(status_code=403, detail="Sin acceso a esta ejecución")
    if not file.filename:
        raise HTTPException(status_code=422, detail="Fichero sin nombre")
    key = _validated_context_key(context_key) if context_key else None
    content = _read_upload(file)
    try:
        rf = save_run_file(
            db, run,
            filename=file.filename,
            content=content,
            content_type=file.content_type,
            kind="aportacion",
            origin="persona",
            uploaded_by=user.id,
            context_key=key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except RunFileStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    db.commit()
    out = run_file_out(rf)
    # La referencia lista para usar como valor en /inputs (mismo formato que ve el agente).
    out["ref"] = file_ref(rf)
    return RunFileOut(**out)


@router.get("/runs/{run_id}/files/{file_id}/download")
def download_run_file(
    run_id: str,
    file_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_user),
):
    run = _require_visible_run(db, run_id, user)
    rf = get_run_file(db, run, file_id)
    if rf is None:
        raise HTTPException(status_code=404, detail="Fichero no encontrado")
    if rf.purged_at is not None:
        raise HTTPException(status_code=410, detail="El binario de este fichero fue purgado por retención")
    if not rf.storage_ref:
        raise HTTPException(status_code=410, detail="Este fichero no custodia binario (solo metadatos)")
    try:
        content = load_run_file_content(rf)
    except RunFileStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    ascii_name = rf.filename.encode("ascii", "replace").decode("ascii").replace('"', "")
    disposition = f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(rf.filename)}"
    return Response(
        content=content,
        media_type=rf.content_type or "application/octet-stream",
        headers={"Content-Disposition": disposition},
    )


@router.post("/runs/{run_id}/messages", response_model=RunDetailOut)
def post_run_message(
    run_id: str,
    text: str | None = Form(default=None, max_length=2000),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    """Escribe al ciclo (multipart: texto y/o ficheros). Solo con el ciclo
    suspendido; si está trabajando, hay que detenerlo antes (POST /pause).
    Sobre un cierre propuesto, el mensaje lo cancela y el trabajo continúa."""
    run = _get_run_or_404(db, run_id)
    if not (
        run.created_by == user.id
        or is_platform_admin(db, user)
        or _user_routed_in_run(db, run, user)
    ):
        raise HTTPException(status_code=403, detail="Sin acceso a esta ejecución")
    uploads = [f for f in (files or []) if f and f.filename]
    payload_files = [
        {"filename": u.filename, "content_type": u.content_type, "content": _read_upload(u)}
        for u in uploads
    ]
    try:
        run = send_user_message(db, run, user, text=text, files=payload_files)
    except (RunBusyError, RunStateError, ValueError) as exc:
        _handle_state_errors(exc)
    except RunFileStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return RunDetailOut(**run_detail_out(db, run))


@router.post("/runs/{run_id}/messages/stream")
def post_run_message_stream(
    run_id: str,
    text: str | None = Form(default=None, max_length=2000),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    run = _get_run_or_404(db, run_id)
    if not (
        run.created_by == user.id
        or is_platform_admin(db, user)
        or _user_routed_in_run(db, run, user)
    ):
        raise HTTPException(status_code=403, detail="Sin acceso a esta ejecución")
    uploads = [f for f in (files or []) if f and f.filename]
    payload_files = [
        {"filename": u.filename, "content_type": u.content_type, "content": _read_upload(u)}
        for u in uploads
    ]
    user_id = user.id

    def events(session: Session) -> Iterator[tuple[str, object]]:
        fresh_run, fresh_user = _stream_entities(session, run_id, user_id)
        return iter_send_user_message(session, fresh_run, fresh_user, text=text, files=payload_files)

    return _stream_run_events(events)


@router.post("/runs/{run_id}/pause", response_model=RunDetailOut)
def post_run_pause(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    """Pide detener un ciclo en marcha; el motor para entre rondas y queda
    en «paused», listo para recibir un mensaje."""
    run = _require_visible_run(db, run_id, user)
    try:
        run = pause_run(db, run, user)
    except (RunBusyError, RunStateError, ValueError) as exc:
        _handle_state_errors(exc)
    return RunDetailOut(**run_detail_out(db, run))


@router.post("/runs/{run_id}/close", response_model=RunDetailOut)
def post_run_close(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    """Confirma el cierre propuesto por el agente (sin esperar al plazo)."""
    run = _require_visible_run(db, run_id, user)
    try:
        run = confirm_close(db, run, user)
    except (RunBusyError, RunStateError, ValueError) as exc:
        _handle_state_errors(exc)
    return RunDetailOut(**run_detail_out(db, run))


@router.post("/runs/{run_id}/resume", response_model=RunDetailOut)
def post_run_resume(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    run = _require_visible_run(db, run_id, user)
    try:
        run = resume_run(db, run, user)
    except (RunBusyError, RunStateError, ValueError) as exc:
        _handle_state_errors(exc)
    return RunDetailOut(**run_detail_out(db, run))


@router.post("/runs/{run_id}/resume/stream")
def post_run_resume_stream(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    _require_visible_run(db, run_id, user)
    user_id = user.id

    def events(session: Session) -> Iterator[tuple[str, object]]:
        fresh_run, fresh_user = _stream_entities(session, run_id, user_id)
        return iter_resume_run(session, fresh_run, fresh_user)

    return _stream_run_events(events)


@router.post("/runs/{run_id}/retry", response_model=RunDetailOut)
def post_run_retry(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    run = _require_visible_run(db, run_id, user)
    try:
        run = retry_run(db, run, user)
    except (RunBusyError, RunStateError, ValueError) as exc:
        _handle_state_errors(exc)
    return RunDetailOut(**run_detail_out(db, run))


@router.post("/runs/{run_id}/retry/stream")
def post_run_retry_stream(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    _require_visible_run(db, run_id, user)
    user_id = user.id

    def events(session: Session) -> Iterator[tuple[str, object]]:
        fresh_run, fresh_user = _stream_entities(session, run_id, user_id)
        return iter_retry_run(session, fresh_run, fresh_user)

    return _stream_run_events(events)


@router.post("/runs/{run_id}/abort", response_model=RunDetailOut)
def post_run_abort(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_run_csrf),
):
    run = _require_visible_run(db, run_id, user)
    try:
        run = abort_run(db, run, user)
    except (RunBusyError, RunStateError, ValueError) as exc:
        _handle_state_errors(exc)
    return RunDetailOut(**run_detail_out(db, run))


@router.post("/runs/tick", response_model=TickOut)
def post_runs_tick(
    db: Session = Depends(get_db),
    x_tick_token: str | None = Header(default=None),
):
    """Barrido de esperas vencidas, invocable por un cron externo (despierta la Container App)."""
    token = (settings.RUNS_TICK_TOKEN or "").strip()
    if not token or x_tick_token != token:
        raise HTTPException(status_code=403, detail="Token de tick inválido")
    from app.core.tenancy import current_tenant_id

    if current_tenant_id():
        return TickOut(woken=wake_due_runs(db))
    from app.services.run_ticker import _tick_once  # sin empresa: todas las empresas

    return TickOut(woken=_tick_once())
