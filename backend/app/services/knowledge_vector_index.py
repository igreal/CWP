"""Índice semántico del conocimiento: troceo de .md → embeddings → pgvector.

El grafo de .md sigue siendo la fuente de verdad; esta tabla es solo un índice
derivado (se reconstruye entero con ``reindex_prefix``/script). El filtro de
seguridad NO vive aquí: la búsqueda recibe los prefijos de área accesibles y
solo devuelve chunks bajo ellos — la ACL la decide ``KnowledgeAccess``.
"""
from __future__ import annotations

import hashlib
import logging
import re
from typing import Any, Iterable

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.knowledge_chunk import KnowledgeChunk
from app.services.embeddings import EmbeddingsError, embed_batch, embed_query, embeddings_enabled

logger = logging.getLogger(__name__)

_HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$")
_INDEXABLE_EXT = (".md", ".txt", ".csv", ".json", ".yaml", ".yml")


class VectorIndexError(RuntimeError):
    pass


def _split_blocks(texto: str) -> list[tuple[str | None, str]]:
    """Divide en bloques por párrafos recordando el encabezado vigente."""
    bloques: list[tuple[str | None, str]] = []
    heading: str | None = None
    buf: list[str] = []
    for linea in texto.split("\n"):
        m = _HEADING_RE.match(linea)
        if m:
            if buf:
                bloques.append((heading, "\n".join(buf).strip()))
                buf = []
            heading = m.group(1).strip()
            continue
        buf.append(linea)
    if buf:
        bloques.append((heading, "\n".join(buf).strip()))
    return [(h, b) for h, b in bloques if b]


def chunk_text(texto: str) -> list[tuple[str | None, str]]:
    """Trocea en ~(heading, texto) de ≤ KNOWLEDGE_CHUNK_CHARS con solape.

    Bloques largos (tablas volcadas de xlsx, páginas enteras de pdf) se parten
    por líneas; cada chunk guarda el encabezado del bloque donde empezó.
    """
    target = max(400, settings.KNOWLEDGE_CHUNK_CHARS)
    overlap = min(settings.KNOWLEDGE_CHUNK_OVERLAP, target // 3)
    chunks: list[tuple[str | None, str]] = []
    buf = ""
    buf_heading: str | None = None

    def flush() -> None:
        nonlocal buf
        if buf:
            chunks.append((buf_heading, buf))
            buf = buf[-overlap:] if overlap else ""

    for heading, bloque in _split_blocks(texto):
        resto = bloque.strip()
        while resto:
            if not buf:
                buf_heading = heading
            if len(buf) + len(resto) + 1 <= target:
                buf = f"{buf}\n{resto}" if buf else resto
                resto = ""
                break
            espacio = target - len(buf)
            if espacio < target // 3 and buf:
                flush()
                continue
            corte = resto.rfind("\n", 0, espacio)
            if corte < espacio // 2:
                corte = espacio
            buf = f"{buf}\n{resto[:corte]}" if buf else resto[:corte]
            buf = buf.strip()
            resto = resto[corte:]
            flush()
    flush()
    return chunks


def sha_text(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def index_document(db: Session, kb_path: str, texto: str, sha: str = "") -> int:
    """Reindexa un documento del conocimiento. Devuelve nº de chunks creados.

    Idempotente por ``sha``: mismo contenido → no se re-embebe.
    """
    if not embeddings_enabled(db):
        return 0
    sha = sha or sha_text(texto)
    prev = db.execute(
        select(KnowledgeChunk.sha).where(KnowledgeChunk.kb_path == kb_path).limit(1)
    ).scalar()
    if prev == sha:
        return -1  # sin cambios
    db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.kb_path == kb_path))
    trozos = chunk_text(texto)
    if not trozos:
        db.flush()
        return 0
    vectores = embed_batch(db, [t for _, t in trozos])
    creados = 0
    for idx, ((heading, trozo), vec) in enumerate(zip(trozos, vectores)):
        if vec is None:
            continue
        db.add(KnowledgeChunk(
            kb_path=kb_path, chunk_idx=idx, heading=heading, texto=trozo,
            sha=sha, embedding=vec,
        ))
        creados += 1
    db.flush()
    return creados


def remove_document(db: Session, kb_path: str) -> int:
    res = db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.kb_path == kb_path))
    return res.rowcount or 0


def search(
    db: Session,
    consulta: str,
    prefixes: Iterable[str],
    *,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Top-K semántico restringido a los prefijos de área accesibles."""
    prefs = [p for p in prefixes if p]
    if not prefs:
        return []
    try:
        q = embed_query(db, consulta)
    except EmbeddingsError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise EmbeddingsError(str(exc)) from exc
    filtro = or_(*[KnowledgeChunk.kb_path.like(f"{p}%") for p in prefs])
    dist = KnowledgeChunk.embedding.cosine_distance(q).label("dist")
    rows = db.execute(
        select(KnowledgeChunk.kb_path, KnowledgeChunk.chunk_idx, KnowledgeChunk.heading,
               KnowledgeChunk.texto, dist)
        .where(filtro)
        .order_by(dist)
        .limit(limit)
    ).all()
    return [
        {
            "ruta": r.kb_path,
            "chunk": r.chunk_idx,
            "seccion": r.heading,
            "score": round(1.0 - float(r.dist), 4),
            "extracto": r.texto[:600],
        }
        for r in rows
    ]


def indexable(path: str) -> bool:
    return path.lower().endswith(_INDEXABLE_EXT)


def reindex_prefix(db: Session, prefix: str, *, limit_docs: int | None = None) -> dict[str, int]:
    """Re-embebe todo lo indexable bajo un prefijo del almacén del tenant actual.

    Uso: scripts de reindexado o altas de áreas. Devuelve contadores.
    """
    from app.services.knowledge_storage import get_knowledge_storage

    storage = get_knowledge_storage()
    res = {"documentos": 0, "chunks": 0, "sin_cambio": 0, "fallos": 0}

    def _walk(p: str, depth: int = 5) -> list[str]:
        if depth < 0:
            return []
        try:
            entries = storage.list(p)
        except Exception:  # noqa: BLE001
            return []
        out: list[str] = []
        for e in entries:
            if e.is_folder:
                out += _walk(e.path, depth - 1)
            else:
                out.append(e.path)
        return out

    for path in _walk(prefix):
        if limit_docs is not None and res["documentos"] >= limit_docs:
            break
        if not indexable(path):
            continue
        try:
            texto = storage.load(path).decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            res["fallos"] += 1
            continue
        try:
            n = index_document(db, path, texto)
        except Exception:  # noqa: BLE001
            logger.warning("reindex: fallo embebiendo %s", path)
            db.rollback()
            res["fallos"] += 1
            continue
        res["documentos"] += 1
        if n == -1:
            res["sin_cambio"] += 1
        else:
            res["chunks"] += n
            db.commit()
    return res
