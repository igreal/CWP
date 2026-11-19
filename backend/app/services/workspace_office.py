"""CWP10 · F2: artefactos Office coeditables con ONLYOFFICE Docs Community (AGPL, gratuito).

Fidelidad OOXML: el binario (docx/xlsx/pptx) no se convierte; lo edita el Document Server y
cada guardado es una versión nueva del artefacto, custodiada como fichero de la conversación.

- El navegador recibe una configuración firmada (JWT) para abrir el editor.
- El Document Server descarga el fichero y avisa de los guardados por URLs con token propio
  de CWP (no usa la cookie del usuario).
- Varias personas con el mismo artefacto abierto comparten ``document.key`` → coedición.
"""
from __future__ import annotations

import json
import mimetypes
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.models.conversation import ConversationSession
from app.models.user import User
from app.models.workspace import OFFICE_KINDS, WorkspaceArtifact, WorkspaceArtifactVersion
from app.services.workspace_service import WorkspaceError, get_artifact

logger = get_logger(__name__)

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "office"
EXT_KIND = {
    "docx": "document", "doc": "document", "odt": "document", "rtf": "document",
    "xlsx": "sheet", "xls": "sheet", "ods": "sheet", "csv": "sheet",
    "pptx": "presentation", "ppt": "presentation", "odp": "presentation",
}
KIND_DOCTYPE = {"document": "word", "sheet": "cell", "presentation": "slide"}
KIND_BLANK = {"document": "blank.docx", "sheet": "blank.xlsx", "presentation": "blank.pptx"}
# https://api.onlyoffice.com/docs/docs-api/usage-api/callback-handler/ · 2 = listo para guardar, 6 = forzado
SAVE_STATUSES = (2, 6)
TOKEN_MINUTES = 12 * 60


def _secret() -> str:
    return settings.ONLYOFFICE_JWT_SECRET or settings.JWT_SECRET


def _ext(filename: str) -> str:
    return (filename.rsplit(".", 1)[-1] if "." in filename else "").lower()


def kind_for_filename(filename: str) -> str | None:
    return EXT_KIND.get(_ext(filename))


def _sign(claims: dict[str, Any], minutes: int = TOKEN_MINUTES) -> str:
    return jwt.encode({**claims, "exp": datetime.utcnow() + timedelta(minutes=minutes)}, _secret(), algorithm="HS256")


def verify_cwp_token(token: str, artifact_id: str, purpose: str) -> dict[str, Any]:
    try:
        claims = jwt.decode(token, _secret(), algorithms=["HS256"])
    except JWTError as exc:
        raise WorkspaceError("Token no válido", 401) from exc
    if claims.get("aid") != str(artifact_id) or claims.get("purpose") != purpose:
        raise WorkspaceError("Token no válido para este recurso", 403)
    return claims


def _current_file(db: Session, artifact: WorkspaceArtifact):
    from app.models.conversation_file import ConversationFile

    cf = db.get(ConversationFile, artifact.file_id) if artifact.file_id else None
    if cf is None or not cf.storage_ref:
        raise WorkspaceError("El artefacto no tiene fichero", 404)
    return cf


def create_office_artifact(
    db: Session, session: ConversationSession, *, author: str, kind: str | None = None,
    file_id: str | None = None, title: str | None = None,
) -> WorkspaceArtifact:
    """Artefacto Office desde un fichero de la conversación (``file_id``) o en blanco (``kind``)."""
    from app.services.conversation_file_service import (
        get_conversation_file,
        load_conversation_file_content,
        save_conversation_file,
    )

    if file_id:
        src = get_conversation_file(db, session, file_id)
        if src is None:
            raise WorkspaceError("Fichero no encontrado en esta conversación", 404)
        kind = kind_for_filename(src.filename)
        if kind is None:
            raise WorkspaceError("Formato no soportado por el editor Office", 415)
        # Copia propia: editar el artefacto no altera el fichero original del chat.
        cf = save_conversation_file(db, session, filename=src.filename, content=load_conversation_file_content(src),
                                    content_type=src.content_type, origin="agente" if author == "agent" else "persona")
        title = title or src.filename
    else:
        if kind not in OFFICE_KINDS:
            raise WorkspaceError(f"Tipo Office no soportado: {kind}")
        blank = KIND_BLANK[kind]
        title = (title or "Sin título").strip()[:150]
        filename = f"{title}.{_ext(blank)}"
        cf = save_conversation_file(db, session, filename=filename, content=(ASSETS / blank).read_bytes(),
                                    content_type=mimetypes.guess_type(filename)[0],
                                    origin="agente" if author == "agent" else "persona")
    a = WorkspaceArtifact(session_id=session.id, kind=kind, title=(title or cf.filename)[:200], content="",
                          file_id=cf.id, version=1, created_by=author, updated_by=author)
    db.add(a)
    db.flush()
    db.add(WorkspaceArtifactVersion(artifact_id=a.id, version=1, content="", file_id=cf.id, author=author))
    return a


def replace_office_file(
    db: Session, session: ConversationSession, artifact: WorkspaceArtifact, *, content: bytes, author: str,
    base_version: int | None = None,
) -> WorkspaceArtifact:
    """Nueva versión con otro binario (guardado del editor o fichero producido por el agente)."""
    from app.services.conversation_file_service import save_conversation_file

    if artifact.kind not in OFFICE_KINDS:
        raise WorkspaceError("El artefacto no es Office")
    if base_version is not None and int(base_version) != artifact.version:
        raise WorkspaceError("El artefacto ha cambiado", 409)
    prev = _current_file(db, artifact)
    cf = save_conversation_file(db, session, filename=prev.filename, content=content, content_type=prev.content_type,
                                origin="agente" if author == "agent" else "persona")
    artifact.file_id = cf.id
    artifact.version += 1
    artifact.updated_by = author
    artifact.updated_at = datetime.utcnow()
    db.add(WorkspaceArtifactVersion(artifact_id=artifact.id, version=artifact.version, content="", file_id=cf.id,
                                    author=author))
    return artifact


def editor_config(db: Session, session: ConversationSession, user: User, artifact_id: str) -> dict[str, Any]:
    if not settings.ONLYOFFICE_ENABLED or not settings.ONLYOFFICE_PUBLIC_URL:
        return {"enabled": False}
    a = get_artifact(db, session, artifact_id)
    if a.kind not in OFFICE_KINDS:
        raise WorkspaceError("El artefacto no es Office")
    cf = _current_file(db, a)
    base = settings.CWP_INTERNAL_BASE_URL.rstrip("/")
    claims = {"aid": str(a.id), "tid": str(a.tenant_id), "sid": str(session.id)}
    download = _sign({**claims, "purpose": "download"})
    callback = _sign({**claims, "purpose": "callback", "uid": str(user.id)})
    config: dict[str, Any] = {
        "documentType": KIND_DOCTYPE[a.kind],
        "document": {
            "fileType": _ext(cf.filename),
            "key": f"{a.id}-v{a.version}",
            "title": cf.filename,
            "url": f"{base}/api/office/files/{a.id}?t={download}",
            "permissions": {"edit": True, "download": True, "print": True, "comment": True, "review": True},
        },
        "editorConfig": {
            "mode": "edit",
            "lang": "es",
            "callbackUrl": f"{base}/api/office/callback/{a.id}?t={callback}",
            "user": {"id": str(user.id), "name": (user.display_name or user.email or "")[:80]},
            "coEditing": {"mode": "fast", "change": True},
            "customization": {"forcesave": True, "autosave": True, "compactHeader": True},
        },
    }
    config["token"] = jwt.encode(config, _secret(), algorithm="HS256")
    return {"enabled": True, "api_url": f"{settings.ONLYOFFICE_PUBLIC_URL.rstrip('/')}/web-apps/apps/api/documents/api.js",
            "config": config, "version": a.version}


def _callback_payload(body: dict[str, Any], authorization: str | None) -> dict[str, Any]:
    """Con JWT activo, el Document Server firma el cuerpo (campo ``token`` o cabecera)."""
    token = body.get("token")
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:]
    if not token:
        raise WorkspaceError("Callback sin firma del Document Server", 401)
    try:
        payload = jwt.decode(token, _secret(), algorithms=["HS256"])
    except JWTError as exc:
        raise WorkspaceError("Firma del Document Server no válida", 401) from exc
    return payload.get("payload", payload)


def _download_saved(url: str) -> bytes:
    """Solo se descarga del Document Server configurado (evita SSRF con una URL arbitraria)."""
    allowed = {urlparse(u).netloc for u in (settings.ONLYOFFICE_INTERNAL_URL, settings.ONLYOFFICE_PUBLIC_URL) if u}
    if urlparse(url).netloc not in allowed:
        raise WorkspaceError("URL de guardado fuera del Document Server", 400)
    if settings.ONLYOFFICE_INTERNAL_URL and settings.ONLYOFFICE_PUBLIC_URL:
        url = url.replace(settings.ONLYOFFICE_PUBLIC_URL.rstrip("/"), settings.ONLYOFFICE_INTERNAL_URL.rstrip("/"), 1)
    with httpx.Client(timeout=60) as client:
        res = client.get(url)
        res.raise_for_status()
        return res.content


def handle_callback(db: Session, artifact: WorkspaceArtifact, body: dict[str, Any],
                    authorization: str | None, downloader=_download_saved) -> dict[str, Any]:
    payload = _callback_payload(body, authorization)
    status = int(payload.get("status") or 0)
    if status not in SAVE_STATUSES:
        return {"error": 0}
    key = str(payload.get("key") or "")
    if not key.startswith(f"{artifact.id}-v"):
        raise WorkspaceError("Clave de documento ajena al artefacto", 400)
    users = payload.get("users") or []
    author = f"user:{users[0]}" if users else "user:onlyoffice"
    content = downloader(str(payload.get("url") or ""))
    session = db.get(ConversationSession, artifact.session_id)
    replace_office_file(db, session, artifact, content=content, author=author)
    from app.services.inbox_service import record_audit

    record_audit(db, correlation_id=session.correlation_id, actor_type="user", actor_label="ONLYOFFICE",
                 action="artefacto Office guardado", detail=json.dumps({"artefacto": str(artifact.id),
                                                                        "version": artifact.version})[:500],
                 session_id=session.id, agent_id=session.agent_id)
    db.commit()
    return {"error": 0}
