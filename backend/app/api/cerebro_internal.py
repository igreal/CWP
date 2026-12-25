"""API interna «cerebro»: el puente entre el mundo exterior y el conocimiento.

La consume el servicio ``mcp-cerebro`` (MCP streamable-http expuesto vía proxy
inverso) para que cualquier LLM/agente externo pueda consultar el segundo
cerebro del tenant. Autenticación: ``X-CWP-Internal`` (mismo token que el resto
de endpoints internos) — el token público del MCP lo valida el propio servidor
MCP, no llega aquí.

Perímetro:
- lectura: todo el conocimiento del tenant (es el cerebro del dueño);
- escritura: solo bajo ``CEREBRO_INBOX_PREFIX`` (inbox/) — cuarentena que un
  agente curador revisa antes de integrarla (CWM: nada externo toca lo curado).
"""
from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.internal_auth import check_internal
from app.core.tenancy import tenant_scope
from app.services.knowledge_storage import (
    KnowledgePathError,
    KnowledgeStorageError,
    get_knowledge_storage,
    normalize_knowledge_path,
)

internal = APIRouter()

_TEXT_EXT = (".md", ".txt", ".csv", ".json", ".yaml", ".yml")
_MAX_READ = 20000


def _resolve_tenant(db: Session, tenant: Optional[str]) -> str:
    """slug/uuid pedido → uuid; vacío = CEREBRO_TENANT_SLUG → default → único."""
    slug = (tenant or settings.CEREBRO_TENANT_SLUG or "").strip()
    if not slug:
        slug = (settings.CWP_DEFAULT_TENANT or "").strip()
    if slug:
        tid = db.execute(
            text("SELECT id FROM tenants WHERE slug = :t OR id::text = :t"), {"t": slug}
        ).scalar()
        if tid is None:
            raise HTTPException(404, f"Empresa «{slug}» no encontrada")
        return str(tid)
    tid = db.execute(text("SELECT id FROM tenants ORDER BY created_at LIMIT 1")).scalar()
    if tid is None:
        raise HTTPException(404, "No hay ninguna empresa en la plataforma")
    return str(tid)


def _all_area_prefixes(db: Session) -> dict[str, str]:
    """prefijo → slug de todas las áreas de conocimiento del tenant."""
    from app.models.knowledge_area import KnowledgeArea

    return {a.path_prefix: a.slug for a in db.query(KnowledgeArea).all()}


def _area_for(prefix2slug: dict[str, str], path: str) -> str | None:
    return next((s for p, s in prefix2slug.items() if path.startswith(p)), None)


@internal.get("/estado")
def estado(
    tenant: Optional[str] = Query(None),
    _t: None = Depends(check_internal),
    db: Session = Depends(get_db),
):
    from app.models.knowledge_chunk import KnowledgeChunk
    from app.services.embeddings import embeddings_enabled

    tid = _resolve_tenant(db, tenant)
    with tenant_scope(tid):
        areas = _all_area_prefixes(db)
        n_chunks = db.query(KnowledgeChunk).count()
        docs = len(
            {e.path for e in _walk_all() if not e.is_folder}
        )
        return {
            "ok": True,
            "tenant": tid,
            "areas": [{"slug": s, "prefix": p} for p, s in areas.items()],
            "documentos": docs,
            "chunks_indexados": n_chunks,
            "embeddings": embeddings_enabled(db),
            "inbox": settings.CEREBRO_INBOX_PREFIX,
        }


def _walk_all():
    storage = get_knowledge_storage()
    out = []

    def _w(prefix: str, depth: int = 5):
        if depth < 0:
            return
        try:
            entries = storage.list(prefix)
        except Exception:  # noqa: BLE001
            return
        out.extend(entries)
        for e in entries:
            if e.is_folder:
                _w(e.path, depth - 1)

    _w("")
    return out


@internal.get("/buscar")
def buscar(
    q: str = Query(..., min_length=1),
    limite: int = Query(8, ge=1, le=20),
    modo: str = Query("semantico"),
    tenant: Optional[str] = Query(None),
    _t: None = Depends(check_internal),
    db: Session = Depends(get_db),
):
    tid = _resolve_tenant(db, tenant)
    with tenant_scope(tid):
        areas = _all_area_prefixes(db)
        if modo == "semantico":
            from app.services.embeddings import EmbeddingsError
            from app.services.knowledge_vector_index import search

            try:
                hits = search(db, q, areas.keys(), limit=limite)
            except EmbeddingsError as exc:
                # Sin embeddings operativos (sin clave, sin crédito, red): cae a
                # búsqueda literal en vez de devolver un error sin resultados.
                out = _buscar_texto(db, q)
                out["nota_semantica"] = f"búsqueda semántica no disponible: {exc}"
                return out
            for h in hits:
                h["area"] = _area_for(areas, h["ruta"])
            return {"ok": True, "modo": modo, "resultados": hits, "total": len(hits)}
        return _buscar_texto(db, q)


def _buscar_texto(db: Session, q: str) -> dict:
    """Recorrido literal por las áreas (buscar_conocimiento con grant total)."""
    from app.services.knowledge_access import KnowledgeAccess, KnowledgeAreaGrant
    from app.services.knowledge_tools import _execute_buscar
    from app.models.knowledge_area import KnowledgeArea

    acc = KnowledgeAccess()
    for a in db.query(KnowledgeArea).all():
        acc.areas[a.slug] = KnowledgeAreaGrant(
            slug=a.slug, name=a.name, path_prefix=a.path_prefix,
            description=a.description, level="read",
        )
    return json.loads(_execute_buscar({"consulta": q}, acc))


@internal.get("/listar")
def listar(
    path: str = Query("", max_length=500),
    tenant: Optional[str] = Query(None),
    _t: None = Depends(check_internal),
    db: Session = Depends(get_db),
):
    tid = _resolve_tenant(db, tenant)
    with tenant_scope(tid):
        areas = _all_area_prefixes(db)
        if not path:
            return {"ok": True, "entradas": [{"ruta": p, "area": s} for p, s in areas.items()]}
        try:
            normalized = normalize_knowledge_path(path)
        except KnowledgePathError as exc:
            raise HTTPException(400, str(exc))
        try:
            entries = get_knowledge_storage().list(normalized)
        except KnowledgeStorageError as exc:
            raise HTTPException(404, str(exc))
        return {
            "ok": True,
            "ruta": normalized,
            "entradas": [
                {
                    "ruta": e.path,
                    "nombre": e.name,
                    "carpeta": e.is_folder,
                    "size_bytes": e.size_bytes,
                }
                for e in entries
            ],
        }


@internal.get("/leer")
def leer(
    path: str = Query(..., max_length=500),
    desde: int = Query(0, ge=0),
    tenant: Optional[str] = Query(None),
    _t: None = Depends(check_internal),
    db: Session = Depends(get_db),
):
    tid = _resolve_tenant(db, tenant)
    with tenant_scope(tid):
        try:
            normalized = normalize_knowledge_path(path)
        except KnowledgePathError as exc:
            raise HTTPException(400, str(exc))
        try:
            content = get_knowledge_storage().load(normalized)
        except KnowledgeStorageError as exc:
            raise HTTPException(404, str(exc))
        if not normalized.lower().endswith(_TEXT_EXT):
            return {
                "ok": True, "ruta": normalized, "contenido": None,
                "size_bytes": len(content),
                "nota": "binario: no se devuelve como texto",
            }
        texto = content.decode("utf-8", errors="replace")
        trozo = texto[desde : desde + _MAX_READ]
        return {
            "ok": True,
            "ruta": normalized,
            "desde": desde,
            "contenido": trozo,
            "truncado": desde + _MAX_READ < len(texto),
            "siguiente_desde": desde + _MAX_READ if desde + _MAX_READ < len(texto) else None,
            "area": _area_for(_all_area_prefixes(db), normalized),
        }


class GuardarIn(BaseModel):
    ruta: str
    contenido: str
    motivo: str = ""
    tenant: Optional[str] = None


@internal.put("/guardar")
def guardar(
    data: GuardarIn,
    _t: None = Depends(check_internal),
    db: Session = Depends(get_db),
):
    tid = _resolve_tenant(db, data.tenant)
    with tenant_scope(tid):
        prefix = settings.CEREBRO_INBOX_PREFIX
        raw = (data.ruta or "").strip().lstrip("/")
        if not raw.startswith(prefix):
            raw = f"{prefix}{raw}"
        try:
            normalized = normalize_knowledge_path(raw)
        except KnowledgePathError as exc:
            raise HTTPException(400, str(exc))
        if not normalized.startswith(prefix):
            raise HTTPException(403, "La escritura externa solo puede ir a inbox/")
        if not normalized.lower().endswith(_TEXT_EXT):
            normalized = f"{normalized}.md"
        limite = settings.CEREBRO_MAX_WRITE_KB * 1024
        contenido = data.contenido.encode("utf-8")
        if len(contenido) > limite:
            raise HTTPException(413, f"contenido supera {settings.CEREBRO_MAX_WRITE_KB} KB")
        storage = get_knowledge_storage()
        storage.save(normalized, contenido)
        try:
            from app.services.inbox_service import record_audit

            record_audit(
                db,
                correlation_id="cerebro",
                actor_type="external",
                actor_label="mcp-cerebro",
                action="cerebro · documento guardado en inbox",
                detail=f"{normalized} · {len(contenido)} bytes · {data.motivo}"[:500],
                result="OK",
            )
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
        return {"ok": True, "ruta": normalized, "size_bytes": len(contenido)}
