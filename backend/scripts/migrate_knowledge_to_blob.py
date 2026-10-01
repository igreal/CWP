#!/usr/bin/env python3
"""Migra el catálogo SQL de conocimiento (knowledge_docs) al grafo en Blob.

Qué hace (idempotente):
1. Crea el área «general» (prefijo general/) si no existe.
2. Exporta cada knowledge_doc publicado a general/<slug>.md con frontmatter
   (nombre, tipo, versión, cuándo usar / no usar) y el excerpt como cuerpo.
3. Regenera general/README.md como índice navegable de los documentos.
4. Concede lectura del área «general» a los agentes que tenían documentos
   vinculados (tabla agent_knowledge), para que no pierdan acceso al migrar.

No borra nada de SQL: la tabla knowledge_docs queda como referencia histórica.
Requiere almacén configurado (Azurite en local: AZURE_STORAGE_CONNECTION_STRING).
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.database import SessionLocal
from app.models.agent import Agent
from app.models.knowledge_area import AgentKnowledgeGrant
from app.models.knowledge_doc import KnowledgeDoc
from app.services.knowledge_area_service import (
    GENERAL_AREA_DESC,
    GENERAL_AREA_NAME,
    GENERAL_AREA_SLUG,
    ensure_agent_area_grant,
    ensure_general_area,
)
from app.services.knowledge_storage import get_knowledge_storage
from app.services.platform_catalog_service import RUNTIME_STATUSES


def _doc_markdown(doc: KnowledgeDoc) -> str:
    lines = [f"# {doc.name}", ""]
    meta = [
        f"- Tipo: {doc.type}",
        f"- Versión migrada: {doc.version} ({doc.status})",
    ]
    if doc.updated_by:
        meta.append(f"- Última edición: {doc.updated_by}")
    lines.extend(meta + [""])
    if doc.summary:
        lines.extend(["## Resumen", "", doc.summary.strip(), ""])
    if doc.when_use:
        lines.extend(["## Cuándo usar", ""] + [f"- {item}" for item in doc.when_use] + [""])
    if doc.not_for:
        lines.extend(["## No usar para", ""] + [f"- {item}" for item in doc.not_for] + [""])
    if doc.excerpt:
        lines.extend(["## Contenido", "", doc.excerpt.strip(), ""])
    return "\n".join(lines)


def _readme(docs: list[KnowledgeDoc]) -> str:
    lines = [
        f"# {GENERAL_AREA_NAME}",
        "",
        GENERAL_AREA_DESC,
        "",
        "## Documentos",
        "",
    ]
    for doc in docs:
        summary = (doc.summary or "").strip().replace("\n", " ")
        lines.append(f"- `{doc.slug}.md` — {doc.name}" + (f": {summary}" if summary else ""))
    lines.append("")
    return "\n".join(lines)


def migrate(db: Session | None = None) -> dict[str, Any]:
    """Ejecuta la migración. Idempotente: no duplica grants ni áreas.

    Si `db` es None abre y cierra su propia sesión (arranque). Los tests
    pasan la suya y controlan el commit.
    """
    own_session = db is None
    if own_session:
        db = SessionLocal()
    assert db is not None
    storage = get_knowledge_storage()
    try:
        area = ensure_general_area(db)
        print(f"[{'+' if area.slug == GENERAL_AREA_SLUG else '='}] Área: {GENERAL_AREA_SLUG}")

        docs = (
            db.query(KnowledgeDoc)
            .filter(KnowledgeDoc.status.in_(tuple(RUNTIME_STATUSES)))
            .order_by(KnowledgeDoc.slug)
            .all()
        )
        for doc in docs:
            path = f"{area.path_prefix}{doc.slug}.md"
            storage.save(path, _doc_markdown(doc).encode("utf-8"))
            print(f"[+] Migrado: {path}")

        storage.save(f"{area.path_prefix}README.md", _readme(docs).encode("utf-8"))
        print(f"[+] Índice regenerado: {area.path_prefix}README.md")

        existing = {
            g.agent_id
            for g in db.query(AgentKnowledgeGrant).filter(
                AgentKnowledgeGrant.area_id == area.id
            )
        }
        agents = db.query(Agent).all()
        granted = 0
        for agent in agents:
            if not agent.knowledge_docs or agent.id in existing:
                continue
            if ensure_agent_area_grant(db, agent, area, access_level="read"):
                granted += 1
                print(f"[+] Grant read → agente {agent.slug}")
        if own_session:
            db.commit()
        else:
            db.flush()
        print(f"\nHecho: {len(docs)} documentos migrados, {granted} agentes con grant nuevo.")
        return {"docs": len(docs), "granted": granted, "area_id": str(area.id)}
    except Exception:
        if own_session:
            db.rollback()
        raise
    finally:
        if own_session:
            db.close()


def main() -> None:
    migrate()


if __name__ == "__main__":
    from app.services.tenant_service import default_tenant_scope

    with default_tenant_scope():
        main()
