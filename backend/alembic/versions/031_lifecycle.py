"""CWP10 · ciclo de vida de agentes (G1): lifecycle, releases, gates, firmas.

- ``agent_lifecycle``: etapa + riesgo declarado + risk_score vivo por agente (1:1).
- ``agent_release``: snapshot inmutable firmable (instructions_hash).
- ``release_gate``: promoción entre etapas con prerrequisitos + líneas de firma.
- ``release_signature``: firma nominal por línea de defensa.

Revision ID: 031_lifecycle
Revises: 030_documentos
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "031_lifecycle"
down_revision: Union[str, None] = "030_documentos"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_lifecycle",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"),
                  nullable=False, unique=True, index=True),
        sa.Column("stage", sa.String(24), nullable=False, server_default="definicion", index=True),
        sa.Column("risk_level", sa.String(24), nullable=True),
        sa.Column("risk_justification", sa.UnicodeText(), nullable=True),
        sa.Column("risk_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("blocked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("stage_entered_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "agent_release",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("version", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="candidata", index=True),
        sa.Column("instructions_hash", sa.String(64), nullable=False),
        sa.Column("snapshot", PortableJSON, nullable=False, server_default="{}"),
        sa.Column("parent_id", GUID(), sa.ForeignKey("agent_release.id", ondelete="SET NULL"),
                  nullable=True),
        sa.Column("created_by", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"),
                  nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "release_gate",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("release_id", GUID(), sa.ForeignKey("agent_release.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("from_stage", sa.String(24), nullable=False),
        sa.Column("to_stage", sa.String(24), nullable=False),
        sa.Column("state", sa.String(20), nullable=False, server_default="pendiente", index=True),
        sa.Column("prerequisites", PortableJSON, nullable=False, server_default="[]"),
        sa.Column("required_lines", PortableJSON, nullable=False, server_default="[]"),
        sa.Column("opened_by", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"),
                  nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "release_signature",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("gate_id", GUID(), sa.ForeignKey("release_gate.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("line", sa.String(24), nullable=False),
        sa.Column("action", sa.String(16), nullable=False, server_default="firmado"),
        sa.Column("user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"),
                  nullable=True),
        sa.Column("user_name", sa.Unicode(200), nullable=True),
        sa.Column("comment", sa.UnicodeText(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("release_signature")
    op.drop_table("release_gate")
    op.drop_table("agent_release")
    op.drop_table("agent_lifecycle")
