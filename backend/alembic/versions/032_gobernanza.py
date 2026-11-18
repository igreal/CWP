"""CWP10 · gobernanza completa (G4, G7, G8, G10, G12, G13, G17).

- ``tenant_governance``: config por empresa (gates opt-in, € rate, umbral
  risk_score, retención de evidencia, creación de agentes por usuarios, OTel).
- ``eval_dataset``/``eval_case``/``eval_run``: suites de evaluación (G13).
- ``instruction_ack``: lectura obligatoria de instrucciones por release (G8).
- ``agent_dependency``: grafo de dependencias entre agentes (G12).
- ``insight_snapshot``: predicciones materializadas por el worker (G7).
- ALTER ``users.manager_id`` (jerarquía equipo, G17) y
  ``llm_usage_events.cost_eur`` (tipo fijo USD→EUR, G10).

Revision ID: 032_gobernanza
Revises: 031_lifecycle
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "032_gobernanza"
down_revision: Union[str, None] = "031_lifecycle"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tenant_governance",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, unique=True, index=True),
        sa.Column("gates_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("eur_per_usd", sa.Float(), nullable=False, server_default="0.92"),
        sa.Column("risk_threshold", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("evidence_retention_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("allow_user_agent_creation", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("otel_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "eval_dataset",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"),
                  nullable=True, index=True),
        sa.Column("name", sa.Unicode(200), nullable=False),
        sa.Column("description", sa.UnicodeText(), nullable=True),
        sa.Column("policy", PortableJSON, nullable=False, server_default="{}"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "eval_case",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("dataset_id", GUID(), sa.ForeignKey("eval_dataset.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("input", sa.UnicodeText(), nullable=False),
        sa.Column("expected", sa.UnicodeText(), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "eval_run",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("dataset_id", GUID(), sa.ForeignKey("eval_dataset.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("release_id", GUID(), sa.ForeignKey("agent_release.id", ondelete="SET NULL"),
                  nullable=True, index=True),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("passed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("passed_cases", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("results", PortableJSON, nullable=False, server_default="[]"),
        sa.Column("ran_by", sa.String(24), nullable=False, server_default="user"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "instruction_ack",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("release_id", GUID(), sa.ForeignKey("agent_release.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("subject_type", sa.String(16), nullable=False),
        sa.Column("subject_id", GUID(), nullable=False),
        sa.Column("acked_hash", sa.String(64), nullable=False),
        sa.Column("acked_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("release_id", "subject_type", "subject_id", name="uq_instruction_ack"),
    )
    op.create_table(
        "agent_dependency",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("depends_on", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("kind", sa.String(16), nullable=False, server_default="bus"),
        sa.Column("detail", sa.Unicode(300), nullable=True),
        sa.Column("detected_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("agent_id", "depends_on", "kind", name="uq_agent_dependency"),
    )
    op.create_table(
        "insight_snapshot",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("payload", PortableJSON, nullable=False, server_default="{}"),
        sa.Column("computed_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("agent_id", "kind", name="uq_insight_snapshot"),
    )
    op.add_column("users", sa.Column(
        "manager_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    op.create_index("ix_users_manager_id", "users", ["manager_id"])
    op.add_column("llm_usage_events", sa.Column("cost_eur", sa.Numeric(18, 8), nullable=True))


def downgrade() -> None:
    op.drop_column("llm_usage_events", "cost_eur")
    op.drop_index("ix_users_manager_id", "users")
    op.drop_column("users", "manager_id")
    op.drop_table("insight_snapshot")
    op.drop_table("agent_dependency")
    op.drop_table("instruction_ack")
    op.drop_table("eval_run")
    op.drop_table("eval_case")
    op.drop_table("eval_dataset")
    op.drop_table("tenant_governance")
