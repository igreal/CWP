"""Embeddings de texto vía Gemini REST (``embedContent``/``batchEmbedContents``).

Se usa la clave del proveedor «gemini» del catálogo (la misma que sirve el
chat) o ``EMBEDDINGS_API_KEY`` si se define. El endpoint OpenAI-compatible de
Gemini solo admite un input por petición; para el indexado masivo se usa el
REST nativo con lotes de hasta ~100 textos.
"""
from __future__ import annotations

import logging
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings

logger = logging.getLogger(__name__)

_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def _api_key(db: Session | None) -> str | None:
    if settings.EMBEDDINGS_API_KEY.strip():
        return settings.EMBEDDINGS_API_KEY.strip()
    if db is None:
        return None
    try:
        from app.models.tenant import LlmProvider
        from app.services.llm.llm_router import provider_api_key

        p = (
            db.query(LlmProvider)
            .filter(LlmProvider.slug == "gemini", LlmProvider.enabled.is_(True))
            .first()
        )
        if p is not None:
            key = provider_api_key(p)
            if key:
                return key
    except Exception:  # noqa: BLE001
        pass
    return None


def embeddings_enabled(db: Session | None = None) -> bool:
    return bool(_api_key(db))


class EmbeddingsError(RuntimeError):
    pass


def _model() -> str:
    return settings.EMBEDDING_MODEL.strip() or "gemini-embedding-001"


def _dims_param() -> dict[str, Any]:
    # Los modelos gemini-embedding-* emiten 3072 dims; se trunca vía MRL a
    # EMBEDDING_DIMS (768 recomendado: índice 4× más pequeño, calidad similar).
    return {"outputDimensionality": settings.EMBEDDING_DIMS}


def _post(db: Session | None, op: str, payload: dict[str, Any]) -> dict[str, Any]:
    key = _api_key(db)
    if not key:
        raise EmbeddingsError("sin clave de embeddings (proveedor gemini o EMBEDDINGS_API_KEY)")
    url = f"{_BASE}/{_model()}:{op}"
    r = httpx.post(
        url,
        params={"key": key},
        json=payload,
        timeout=settings.EMBEDDING_TIMEOUT_S,
    )
    if r.status_code != 200:
        raise EmbeddingsError(f"Gemini embeddings {r.status_code}: {r.text[:200]}")
    return r.json()


def embed_query(db: Session | None, text: str) -> list[float]:
    """Embedding de una consulta o texto suelto."""
    data = _post(db, "embedContent", {
        "model": f"models/{_model()}",
        "content": {"parts": [{"text": text}]},
        **_dims_param(),
    })
    values = (data.get("embedding") or {}).get("values")
    if not values:
        raise EmbeddingsError("respuesta de embeddings sin vector")
    return [float(v) for v in values]


def embed_batch(db: Session | None, texts: list[str]) -> list[list[float] | None]:
    """Lote de embeddings (máx. EMBEDDING_BATCH por petición a la API).

    Devuelve una lista alineada con ``texts``; las posiciones que la API no
    pudo embeber vienen como None para que el indexador las reintente luego.
    """
    if not texts:
        return []
    out: list[list[float] | None] = []
    batch = max(1, settings.EMBEDDING_BATCH)
    for i in range(0, len(texts), batch):
        grupo = texts[i : i + batch]
        data = _post(db, "batchEmbedContents", {
            "requests": [
                {
                    "model": f"models/{_model()}",
                    "content": {"parts": [{"text": t}]},
                    **_dims_param(),
                }
                for t in grupo
            ]
        })
        vectores = data.get("embeddings") or []
        for j, v in enumerate(vectores):
            vals = (v or {}).get("values")
            out.append([float(x) for x in vals] if vals else None)
        while len(out) < i + len(grupo):
            out.append(None)
    return out
