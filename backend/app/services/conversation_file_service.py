"""Workspace de ficheros de una conversación: mismo Blob y tope que los ciclos."""
from __future__ import annotations

import hashlib
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.conversation import ConversationSession
from app.models.conversation_file import ConversationFile
from app.services.run_file_service import safe_filename
from app.services.run_file_storage import RunFileStorageError, get_run_file_storage


def save_conversation_file(
    db: Session,
    session: ConversationSession,
    *,
    filename: str,
    content: bytes | None,
    content_type: str | None = None,
    origin: str = "persona",
    uploaded_by: str | None = None,
) -> ConversationFile:
    if origin not in ("persona", "agente"):
        raise ValueError(f"Origen de fichero inválido: {origin}")
    if content is not None and len(content) > settings.RUN_FILES_MAX_BYTES:
        mb = settings.RUN_FILES_MAX_BYTES // (1024 * 1024)
        raise ValueError(f"El fichero supera el tamaño máximo ({mb} MB)")
    if content is not None and not content:
        raise ValueError("El fichero está vacío")

    file_id = str(uuid.uuid4())
    storage_ref = None
    if content is not None:
        storage_ref = f"chat/{session.id}/{file_id}"
        get_run_file_storage().save(storage_ref, content)

    cf = ConversationFile(
        id=file_id,
        session_id=session.id,
        filename=safe_filename(filename),
        content_type=(content_type or "application/octet-stream")[:150],
        size_bytes=len(content) if content is not None else 0,
        sha256=hashlib.sha256(content).hexdigest() if content is not None else "",
        origin=origin,
        uploaded_by=uploaded_by,
        storage_ref=storage_ref,
    )
    db.add(cf)
    db.flush()
    return cf


def conversation_file_ref(cf: ConversationFile) -> dict[str, Any]:
    return {
        "file_id": cf.id,
        "nombre": cf.filename,
        "content_type": cf.content_type,
        "size_bytes": cf.size_bytes,
        "sha256": cf.sha256,
        "kind": "aportacion",
    }


def get_conversation_file(
    db: Session, session: ConversationSession, file_id: str
) -> ConversationFile | None:
    try:
        uuid.UUID(str(file_id))
    except (ValueError, AttributeError, TypeError):
        return None
    return (
        db.query(ConversationFile)
        .filter(ConversationFile.id == file_id, ConversationFile.session_id == session.id)
        .first()
    )


def list_conversation_files(db: Session, session: ConversationSession) -> list[ConversationFile]:
    return (
        db.query(ConversationFile)
        .filter(ConversationFile.session_id == session.id)
        .order_by(ConversationFile.created_at)
        .all()
    )


def load_conversation_file_content(cf: ConversationFile) -> bytes:
    if not cf.storage_ref:
        raise RunFileStorageError("Este fichero no custodia binario (solo metadatos)")
    return get_run_file_storage().load(cf.storage_ref)


def file_block(cf: ConversationFile) -> dict[str, Any]:
    return {
        "type": "file",
        "file_id": cf.id,
        "nombre": cf.filename,
        "size_bytes": cf.size_bytes,
        "content_type": cf.content_type,
    }


def file_blocks_from_tool_payloads(tool_results: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Chips de fichero a partir de `fichero` que deja ingest_mcp_result."""
    blocks: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _name, payload in tool_results:
        data = (
            payload.get("data")
            if isinstance(payload, dict) and isinstance(payload.get("data"), dict)
            else payload
        )
        if not isinstance(data, dict):
            continue
        fichero = data.get("fichero")
        if not isinstance(fichero, dict):
            continue
        fid = str(fichero.get("file_id") or "").strip()
        if not fid or fid in seen:
            continue
        seen.add(fid)
        blocks.append(
            {
                "type": "file",
                "file_id": fid,
                "nombre": fichero.get("nombre") or "fichero",
                "size_bytes": fichero.get("size_bytes"),
                "content_type": fichero.get("content_type"),
            }
        )
    return blocks
