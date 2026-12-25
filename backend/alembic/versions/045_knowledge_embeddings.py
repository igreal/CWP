"""CWP10: búsqueda semántica — extensión vector + tabla ``knowledge_chunks``.

Cada .md del grafo de conocimiento se trocea y embebe (Gemini); la consulta
filtra por tenant (mixin + RLS) y por prefijo de área, igual que la ACL del
grafo. EMBEDDING_DIMS debe coincidir con el modelo de embeddings configurado;
cambiarlo exige reindexar.

Revision ID: 045_knowledge_embeddings
Revises: 044_tickets_watchers_uuid
"""
from __future__ import annotations

import os
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

from app.core.db_types import GUID

revision: str = "045_knowledge_embeddings"
down_revision: Union[str, None] = "044_tickets_watchers_uuid"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DIMS = int(os.getenv("EMBEDDING_DIMS", "768"))
_POLICY = "cwp_tenant_isolation"


def _rls(bind) -> None:
    if not bind.dialect.name.startswith("postgres"):
        return
    cond = ("(current_setting('app.bypass_rls', true) = 'on' "
            "OR tenant_id::text = current_setting('app.tenant_id', true))")
    table = "knowledge_chunks"
    bind.execute(sa.text(
        "DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cwp_app') "
        f"THEN GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO cwp_app; END IF; END $$;"))
    bind.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
    bind.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
    bind.execute(sa.text(f"DROP POLICY IF EXISTS {_POLICY} ON {table}"))
    bind.execute(sa.text(f"CREATE POLICY {_POLICY} ON {table} USING {cond} WITH CHECK {cond}"))


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name.startswith("postgres"):
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("kb_path", sa.String(500), nullable=False),
        sa.Column("chunk_idx", sa.Integer(), nullable=False),
        sa.Column("heading", sa.UnicodeText(), nullable=True),
        sa.Column("texto", sa.UnicodeText(), nullable=False),
        sa.Column("sha", sa.String(64), nullable=False),
        sa.Column("embedding", Vector(_DIMS), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Index("ix_knowledge_chunks_tenant_path", "tenant_id", "kb_path"),
    )
    if bind.dialect.name.startswith("postgres"):
        op.execute(
            "CREATE INDEX ix_knowledge_chunks_embedding ON knowledge_chunks "
            "USING hnsw (embedding vector_cosine_ops)"
        )
        _rls(bind)


def downgrade() -> None:
    op.drop_table("knowledge_chunks")
    bind = op.get_bind()
    if bind.dialect.name.startswith("postgres"):
        op.execute("DROP EXTENSION IF EXISTS vector")
