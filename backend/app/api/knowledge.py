"""API de la base de conocimiento: áreas, navegación del grafo y edición.

La segmentación por áreas aplica también a las personas: cada usuario ve solo
las áreas concedidas a su rol (admins ven todo). Editar exige nivel write en
el área además del permiso de página.
"""
from __future__ import annotations

import mimetypes
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import require_page_edit, require_page_view
from app.models.user import User
from app.schemas.knowledge import (
    KnowledgeAreaCreate,
    KnowledgeAreaOut,
    KnowledgeAreaUpdate,
    KnowledgeEntryOut,
    KnowledgeFileOut,
    KnowledgeFileWrite,
    KnowledgeTreeOut,
)
from app.services import knowledge_area_service as area_svc
from app.services.knowledge_access import KnowledgeAccess, resolve_user_knowledge_access
from app.services.knowledge_storage import (
    KnowledgePathError,
    KnowledgeStorageError,
    folder_prefix,
    get_knowledge_storage,
    normalize_knowledge_path,
)

router = APIRouter()

_TEXT_EXTENSIONS = (".md", ".txt", ".csv", ".json", ".yaml", ".yml")


def _area_out(area, access: KnowledgeAccess) -> KnowledgeAreaOut:
    grant = access.areas.get(area.slug)
    return KnowledgeAreaOut(
        slug=area.slug,
        name=area.name,
        path_prefix=area.path_prefix,
        description=area.description,
        my_level=grant.level if grant else None,
        updated_at=area.updated_at.isoformat() if area.updated_at else None,
        general=getattr(area, "department_id", None) is None,
        department_id=str(area.department_id) if getattr(area, "department_id", None) else None,
    )


def _require_general_editor(db: Session, user: User, area) -> None:
    """CWP 5.0: el conocimiento general de la empresa solo lo gestiona su administrador."""
    from app.services.department_service import is_company_admin

    if getattr(area, "department_id", None) is None and not is_company_admin(db, user):
        raise HTTPException(status_code=403,
                            detail="El conocimiento general de la empresa solo lo gestiona su administrador")


def _normalized_or_400(raw: str, *, allow_empty: bool = False) -> str:
    try:
        return normalize_knowledge_path(raw, allow_empty=allow_empty)
    except KnowledgePathError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _require_read(access: KnowledgeAccess, path: str) -> None:
    if not access.can_read(path):
        raise HTTPException(status_code=403, detail="No tienes acceso a esta área de conocimiento")


def _require_write(access: KnowledgeAccess, path: str) -> None:
    if not access.can_write(path):
        raise HTTPException(
            status_code=403, detail="No tienes permiso de escritura en esta área de conocimiento"
        )


def _audit_user_knowledge_write(db: Session, user: User, action: str, detail: str) -> None:
    from app.services.inbox_service import record_audit

    record_audit(
        db,
        correlation_id="knowledge",
        actor_type="user",
        actor_label=user.email,
        action=action,
        detail=detail[:500],
        result="OK",
        user_id=user.id,
    )
    db.commit()


# ---------------------------------------------------------------------------
# Áreas
# ---------------------------------------------------------------------------


@router.get("/knowledge/areas", response_model=list[KnowledgeAreaOut])
async def list_knowledge_areas(
    db: Session = Depends(get_db),
    user: User = Depends(require_page_view("conocimiento")),
):
    """Áreas visibles para el usuario (todas si es admin, con su nivel)."""
    access = resolve_user_knowledge_access(db, user)
    areas = area_svc.list_areas(db)
    return [_area_out(a, access) for a in areas if a.slug in access.areas]


@router.post("/knowledge/areas", response_model=KnowledgeAreaOut, status_code=201)
async def create_knowledge_area(
    body: KnowledgeAreaCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_page_edit("conocimiento")),
):
    data = body.model_dump()
    if data.get("general"):
        from app.services.department_service import is_company_admin

        if not is_company_admin(db, user):
            raise HTTPException(status_code=403, detail="Solo el administrador de la empresa crea conocimiento general")
    try:
        area = area_svc.create_area(db, data)
    except (ValueError, KnowledgeStorageError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _audit_user_knowledge_write(
        db, user, "conocimiento · área creada", f"{area.slug} ({area.name})"
    )
    return _area_out(area, resolve_user_knowledge_access(db, user))


@router.patch("/knowledge/areas/{slug}", response_model=KnowledgeAreaOut)
async def update_knowledge_area(
    slug: str,
    body: KnowledgeAreaUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_page_edit("conocimiento")),
):
    area = area_svc.get_area(db, slug)
    if not area:
        raise HTTPException(status_code=404, detail="Área no encontrada")
    _require_general_editor(db, user, area)
    try:
        area = area_svc.update_area(db, area, body.model_dump(exclude_unset=True))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _area_out(area, resolve_user_knowledge_access(db, user))


@router.delete("/knowledge/areas/{slug}", status_code=204)
async def delete_knowledge_area(
    slug: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_page_edit("conocimiento")),
):
    area = area_svc.get_area(db, slug)
    if not area:
        raise HTTPException(status_code=404, detail="Área no encontrada")
    _require_general_editor(db, user, area)
    try:
        area_svc.delete_area(db, area)
    except (ValueError, KnowledgeStorageError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    _audit_user_knowledge_write(db, user, "conocimiento · área eliminada", slug)


# ---------------------------------------------------------------------------
# Navegación y ficheros
# ---------------------------------------------------------------------------


@router.get("/knowledge/tree", response_model=KnowledgeTreeOut)
async def knowledge_tree(
    path: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(require_page_view("conocimiento")),
):
    access = resolve_user_knowledge_access(db, user)
    normalized = _normalized_or_400(path, allow_empty=True)
    if not normalized:
        # Raíz: las áreas accesibles como carpetas.
        entries = [
            KnowledgeEntryOut(path=g.path_prefix, name=g.slug, is_folder=True)
            for g in access.areas.values()
        ]
        return KnowledgeTreeOut(path="", can_write=False, entries=entries)
    prefix = folder_prefix(normalized)
    _require_read(access, prefix)
    try:
        entries = get_knowledge_storage().list(prefix)
    except KnowledgeStorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return KnowledgeTreeOut(
        path=prefix,
        can_write=access.can_write(prefix),
        entries=[
            KnowledgeEntryOut(
                path=e.path,
                name=e.name,
                is_folder=e.is_folder,
                size_bytes=e.size_bytes,
                updated_at=e.updated_at,
            )
            for e in entries
        ],
    )


@router.get("/knowledge/file", response_model=KnowledgeFileOut)
async def read_knowledge_file(
    path: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_page_view("conocimiento")),
):
    access = resolve_user_knowledge_access(db, user)
    normalized = _normalized_or_400(path)
    _require_read(access, normalized)
    try:
        content = get_knowledge_storage().load(normalized)
    except KnowledgeStorageError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    is_text = any(normalized.lower().endswith(ext) for ext in _TEXT_EXTENSIONS)
    text: str | None = None
    if is_text:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            is_text = False
    return KnowledgeFileOut(
        path=normalized,
        is_text=is_text,
        content=text,
        size_bytes=len(content),
        can_write=access.can_write(normalized),
    )


@router.get("/knowledge/file/download")
async def download_knowledge_file(
    path: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_page_view("conocimiento")),
):
    access = resolve_user_knowledge_access(db, user)
    normalized = _normalized_or_400(path)
    _require_read(access, normalized)
    try:
        content = get_knowledge_storage().load(normalized)
    except KnowledgeStorageError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    filename = normalized.rsplit("/", 1)[-1]
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
        },
    )


@router.put("/knowledge/file", response_model=KnowledgeFileOut)
async def write_knowledge_file(
    body: KnowledgeFileWrite,
    db: Session = Depends(get_db),
    user: User = Depends(require_page_edit("conocimiento")),
):
    access = resolve_user_knowledge_access(db, user)
    normalized = _normalized_or_400(body.path)
    _require_write(access, normalized)
    if not any(normalized.lower().endswith(ext) for ext in _TEXT_EXTENSIONS):
        raise HTTPException(
            status_code=400,
            detail=f"Solo se editan como texto: {', '.join(_TEXT_EXTENSIONS)}. Para binarios usa la subida de ficheros.",
        )
    payload = body.content.encode("utf-8")
    if len(payload) > settings.KNOWLEDGE_MAX_FILE_BYTES:
        mb = settings.KNOWLEDGE_MAX_FILE_BYTES // (1024 * 1024)
        raise HTTPException(status_code=400, detail=f"El documento supera el tamaño máximo ({mb} MB)")
    try:
        get_knowledge_storage().save(normalized, payload)
    except KnowledgeStorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    _audit_user_knowledge_write(
        db, user, "conocimiento · documento escrito", f"{normalized} · {len(payload)} bytes"
    )
    return KnowledgeFileOut(
        path=normalized,
        is_text=True,
        content=body.content,
        size_bytes=len(payload),
        can_write=True,
    )


@router.post("/knowledge/upload", response_model=KnowledgeFileOut)
async def upload_knowledge_file(
    folder: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_page_edit("conocimiento")),
):
    """Sube un fichero (plantillas docx/xlsx, PDFs…) a una carpeta del área."""
    access = resolve_user_knowledge_access(db, user)
    prefix = folder_prefix(_normalized_or_400(folder))
    _require_write(access, prefix)
    filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not filename:
        raise HTTPException(status_code=400, detail="El fichero no tiene nombre")
    path = _normalized_or_400(f"{prefix}{filename}")
    content = file.file.read(settings.KNOWLEDGE_MAX_FILE_BYTES + 1)
    if len(content) > settings.KNOWLEDGE_MAX_FILE_BYTES:
        mb = settings.KNOWLEDGE_MAX_FILE_BYTES // (1024 * 1024)
        raise HTTPException(status_code=400, detail=f"El fichero supera el tamaño máximo ({mb} MB)")
    if not content:
        raise HTTPException(status_code=400, detail="El fichero está vacío")
    try:
        get_knowledge_storage().save(path, content)
    except KnowledgeStorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    _audit_user_knowledge_write(
        db, user, "conocimiento · fichero subido", f"{path} · {len(content)} bytes"
    )
    return KnowledgeFileOut(path=path, is_text=False, size_bytes=len(content), can_write=True)


@router.delete("/knowledge/file", status_code=204)
async def delete_knowledge_file(
    path: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_page_edit("conocimiento")),
):
    access = resolve_user_knowledge_access(db, user)
    normalized = _normalized_or_400(path)
    _require_write(access, normalized)
    try:
        get_knowledge_storage().delete(normalized)
    except KnowledgeStorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    _audit_user_knowledge_write(db, user, "conocimiento · documento eliminado", normalized)
