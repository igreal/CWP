"""CWP 7.0 · gestor de documentos (general compartido + por departamento).

- ``documents``: ficheros de personas y agentes. ``department_id NULL`` = general
  (lo ven todos los departamentos); con departamento, solo lo ve ese.

Revision ID: 030_documentos
Revises: 029_ui_branding_ia
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID

revision: str = "030_documentos"
down_revision: Union[str, None] = "029_ui_branding_ia"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "documents",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("department_id", GUID(), sa.ForeignKey("departments.id", ondelete="SET NULL"),
                  nullable=True, index=True),
        sa.Column("filename", sa.Unicode(300), nullable=False),
        sa.Column("content_type", sa.String(150), nullable=False, server_default="application/octet-stream"),
        sa.Column("size_bytes", sa.Integer, nullable=False, server_default="0"),
        sa.Column("sha256", sa.String(64), nullable=False, server_default=""),
        sa.Column("storage_ref", sa.String(400), nullable=False, server_default=""),
        sa.Column("uploaded_by_kind", sa.String(10), nullable=False, server_default="persona"),
        sa.Column("uploaded_by_ref", sa.String(120), nullable=True),
        sa.Column("uploaded_by_label", sa.Unicode(160), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("documents")
