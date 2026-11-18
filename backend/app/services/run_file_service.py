"""Ficheros de ciclos (B1): registro de artefactos con hash, tope y retención.

El binario vive en el almacén (run_file_storage); aquí se gestiona la tabla
run_files (metadatos + sha256) y las reglas de dominio: qué tipos existen,
cuánto puede pesar un fichero y cuándo se purga el binario. El contexto del
run solo ve referencias (file_ref), nunca los bytes.
"""
from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.models.agent_run import RUN_FILE_KINDS, RUN_FINAL_STATUSES, AgentRun, RunFile
from app.services.run_file_storage import RunFileStorageError, get_run_file_storage

logger = get_logger(__name__)

_FILENAME_CTRL_RE = re.compile(r"[\x00-\x1F\x7F]")

# Un xlsx real es un ZIP con [Content_Types], workbook, sheet y rels: por
# debajo de ~4 KB no existe. Misma cota para el resto de OOXML / OLE / ZIP.
# PDF mínimo con catálogo suele superar unos cientos de bytes.
_IMPLAUSIBLE_MIN_BYTES = {
    ".xlsx": 4096,
    ".xlsm": 4096,
    ".xls": 4096,
    ".docx": 4096,
    ".doc": 4096,
    ".pptx": 4096,
    ".zip": 4096,
    ".pdf": 256,
}


def _file_ext(name: str) -> str:
    base = str(name or "").replace("\\", "/").rsplit("/", 1)[-1]
    if "." not in base or base.startswith("."):
        return ""
    return "." + base.rsplit(".", 1)[-1].lower()


def is_implausible_run_file(filename: str, size_bytes: int) -> bool:
    """True si el tamaño no es plausible para el tipo (xlsx < 4 KB, etc.)."""
    if size_bytes <= 0:
        return False
    minimum = _IMPLAUSIBLE_MIN_BYTES.get(_file_ext(filename))
    return minimum is not None and size_bytes < minimum


def safe_filename(name: Any) -> str:
    """Nombre presentable y sin rutas: solo el basename, sin caracteres de control."""
    text = str(name or "").replace("\\", "/").rsplit("/", 1)[-1]
    text = _FILENAME_CTRL_RE.sub("", text).strip().strip(".")
    return text[:200] or "fichero"


def save_run_file(
    db: Session,
    run: AgentRun,
    *,
    filename: str,
    content: bytes | None,
    content_type: str | None = None,
    kind: str = "aportacion",
    origin: str = "persona",
    uploaded_by: str | None = None,
    context_key: str | None = None,
    step_seq: int | None = None,
    source_path: str | None = None,
) -> RunFile:
    """Registra un artefacto del ciclo. content=None registra solo metadatos
    (paquete documental no custodiado: la evidencia es el sha256, aportado aparte)."""
    if kind not in RUN_FILE_KINDS:
        raise ValueError(f"Tipo de fichero inválido: {kind}")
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
        storage_ref = f"runs/{run.id}/{file_id}"
        get_run_file_storage().save(storage_ref, content)

    stored_name = safe_filename(filename)
    size_bytes = len(content) if content is not None else 0
    if is_implausible_run_file(stored_name, size_bytes):
        logger.warning(
            f"Fichero de tamaño no plausible para su tipo: {stored_name} · {size_bytes} bytes"
        )

    rf = RunFile(
        id=file_id,
        run_id=run.id,
        context_key=context_key,
        filename=stored_name,
        content_type=(content_type or "application/octet-stream")[:150],
        size_bytes=size_bytes,
        sha256=hashlib.sha256(content).hexdigest() if content is not None else "",
        kind=kind,
        origin=origin,
        step_seq=step_seq,
        uploaded_by=uploaded_by,
        storage_ref=storage_ref,
        source_path=(str(source_path).strip()[:500] or None) if source_path else None,
    )
    db.add(rf)
    db.flush()
    return rf


def file_ref(rf: RunFile) -> dict[str, Any]:
    """Referencia que entra al contexto del run: el agente ve esto, nunca los bytes."""
    ref: dict[str, Any] = {
        "file_id": rf.id,
        "nombre": rf.filename,
        "content_type": rf.content_type,
        "size_bytes": rf.size_bytes,
        "sha256": rf.sha256,
        "kind": rf.kind,
    }
    if rf.source_path:
        ref["origen"] = rf.source_path
    return ref


def get_run_file(db: Session, run: AgentRun, file_id: str) -> RunFile | None:
    # file_id llega de fuera (LLM, path params): si no es un UUID, no existe.
    # Sin esta guarda, SQL Server revienta al comparar con UNIQUEIDENTIFIER.
    try:
        uuid.UUID(str(file_id))
    except (ValueError, AttributeError, TypeError):
        return None
    return (
        db.query(RunFile)
        .filter(RunFile.id == file_id, RunFile.run_id == run.id)
        .first()
    )


def list_run_files(db: Session, run: AgentRun) -> list[RunFile]:
    return (
        db.query(RunFile)
        .filter(RunFile.run_id == run.id)
        .order_by(RunFile.created_at)
        .all()
    )


def load_run_file_content(rf: RunFile) -> bytes:
    if rf.purged_at is not None:
        raise RunFileStorageError("El binario de este fichero ya fue purgado por retención")
    if not rf.storage_ref:
        raise RunFileStorageError("Este fichero no custodia binario (solo metadatos)")
    return get_run_file_storage().load(rf.storage_ref)


def run_file_out(rf: RunFile) -> dict[str, Any]:
    return {
        "id": rf.id,
        "filename": rf.filename,
        "content_type": rf.content_type,
        "size_bytes": rf.size_bytes,
        "sha256": rf.sha256,
        "kind": rf.kind,
        "origin": rf.origin,
        "source_path": rf.source_path,
        "context_key": rf.context_key,
        "step_seq": rf.step_seq,
        "created_at": rf.created_at,
        "purged_at": rf.purged_at,
        "downloadable": bool(rf.storage_ref) and rf.purged_at is None,
        "suspicious": is_implausible_run_file(rf.filename, rf.size_bytes),
    }


def _retention_days(kind: str) -> int:
    if kind == "evidencia":
        return settings.RUN_FILES_RETENTION_DAYS_EVIDENCIA
    if kind == "producto":
        return settings.RUN_FILES_RETENTION_DAYS_PRODUCTO
    return settings.RUN_FILES_RETENTION_DAYS_APORTACION


def purge_expired_run_files(db: Session, *, limit: int = 100) -> int:
    """Borra binarios cuya retención venció (run cerrado) y marca purged_at.

    Los metadatos y el sha256 se conservan siempre. La invoca el ticker;
    las lifecycle policies de Blob quedan como red de seguridad opcional.
    """
    now = datetime.utcnow()
    min_days = min(_retention_days(k) for k in RUN_FILE_KINDS)
    candidates = (
        db.query(RunFile)
        .join(AgentRun, AgentRun.id == RunFile.run_id)
        .filter(
            RunFile.purged_at.is_(None),
            RunFile.storage_ref.isnot(None),
            AgentRun.status.in_(RUN_FINAL_STATUSES),
            AgentRun.finished_at.isnot(None),
            AgentRun.finished_at <= now - timedelta(days=min_days),
        )
        .limit(limit)
        .all()
    )
    purged = 0
    storage = get_run_file_storage()
    for rf in candidates:
        finished = rf.run.finished_at
        if finished is None or finished > now - timedelta(days=_retention_days(rf.kind)):
            continue
        try:
            storage.delete(rf.storage_ref)
        except RunFileStorageError as exc:
            logger.error("No se pudo purgar el fichero %s: %s", rf.id, exc)
            continue
        rf.purged_at = now
        purged += 1
    if purged:
        db.commit()
    return purged
