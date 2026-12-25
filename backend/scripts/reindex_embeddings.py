#!/usr/bin/env python3
"""Reembebe el conocimiento de una empresa (índice semántico pgvector).

Uso (dentro del contenedor backend o worker):
    python scripts/reindex_embeddings.py [slug-empresa] [prefijo]

Sin argumentos: todas las empresas, todos los .md indexables. Con prefijo
(«fuentes/», «aprendizajes/») solo ese subárbol. Idempotente: solo re-embebe
los documentos cuyo sha cambió.
"""
from __future__ import annotations

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from sqlalchemy import text

from app.core.database import SessionLocal
from app.core.tenancy import system_scope, tenant_scope
from app.services.knowledge_vector_index import reindex_prefix


def main() -> None:
    slug = sys.argv[1] if len(sys.argv) > 1 else ""
    prefix = sys.argv[2] if len(sys.argv) > 2 else ""
    with system_scope():
        db = SessionLocal()
        try:
            if slug:
                tids = db.execute(
                    text("SELECT id FROM tenants WHERE slug = :s OR id::text = :s"),
                    {"s": slug},
                ).scalars().all()
            else:
                tids = db.execute(text("SELECT id FROM tenants")).scalars().all()
            for tid in tids:
                with tenant_scope(str(tid)):
                    res = reindex_prefix(db, prefix)
                    print(f"[{tid}] {res}")
        finally:
            db.close()


if __name__ == "__main__":
    main()
