"""Eventos de uso LLM y catálogo de precios versionado."""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.db_types import GUID

revision: str = "015_llm_usage"
down_revision: Union[str, None] = "014_oauth_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "llm_price_versions",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("deployment", sa.String(length=120), nullable=False),
        sa.Column("input_per_1m", sa.Numeric(precision=14, scale=6), nullable=False),
        sa.Column("output_per_1m", sa.Numeric(precision=14, scale=6), nullable=False),
        sa.Column("cached_per_1m", sa.Numeric(precision=14, scale=6), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("effective_from", sa.DateTime(), nullable=False),
        sa.Column("effective_to", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_llm_price_versions_deployment", "llm_price_versions", ["deployment"])
    op.create_index(
        "ix_llm_price_versions_deployment_from",
        "llm_price_versions",
        ["deployment", "effective_from"],
    )

    op.create_table(
        "llm_usage_events",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("agent_id", GUID(), nullable=True),
        sa.Column("user_id", GUID(), nullable=True),
        sa.Column("surface", sa.String(length=16), nullable=False),
        sa.Column("run_id", GUID(), nullable=True),
        sa.Column("conversation_id", GUID(), nullable=True),
        sa.Column("deployment", sa.String(length=120), nullable=True),
        sa.Column("response_model", sa.String(length=120), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), nullable=False),
        sa.Column("total_tokens", sa.Integer(), nullable=False),
        sa.Column("cached_tokens", sa.Integer(), nullable=True),
        sa.Column("reasoning_tokens", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("finish_reason", sa.String(length=40), nullable=True),
        sa.Column("request_id", sa.String(length=120), nullable=True),
        sa.Column("estimated_cost", sa.Numeric(precision=18, scale=8), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("price_version_id", GUID(), nullable=True),
        sa.Column("dry_run", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["run_id"], ["agent_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversation_sessions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["price_version_id"], ["llm_price_versions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_llm_usage_events_agent_id", "llm_usage_events", ["agent_id"])
    op.create_index("ix_llm_usage_events_user_id", "llm_usage_events", ["user_id"])
    op.create_index("ix_llm_usage_events_surface", "llm_usage_events", ["surface"])
    op.create_index("ix_llm_usage_events_run_id", "llm_usage_events", ["run_id"])
    op.create_index("ix_llm_usage_events_conversation_id", "llm_usage_events", ["conversation_id"])
    op.create_index("ix_llm_usage_events_deployment", "llm_usage_events", ["deployment"])
    op.create_index("ix_llm_usage_events_created_at", "llm_usage_events", ["created_at"])
    op.create_index(
        "ix_llm_usage_events_agent_created",
        "llm_usage_events",
        ["agent_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_llm_usage_events_agent_created", table_name="llm_usage_events")
    op.drop_index("ix_llm_usage_events_created_at", table_name="llm_usage_events")
    op.drop_index("ix_llm_usage_events_deployment", table_name="llm_usage_events")
    op.drop_index("ix_llm_usage_events_conversation_id", table_name="llm_usage_events")
    op.drop_index("ix_llm_usage_events_run_id", table_name="llm_usage_events")
    op.drop_index("ix_llm_usage_events_surface", table_name="llm_usage_events")
    op.drop_index("ix_llm_usage_events_user_id", table_name="llm_usage_events")
    op.drop_index("ix_llm_usage_events_agent_id", table_name="llm_usage_events")
    op.drop_table("llm_usage_events")
    op.drop_index("ix_llm_price_versions_deployment_from", table_name="llm_price_versions")
    op.drop_index("ix_llm_price_versions_deployment", table_name="llm_price_versions")
    op.drop_table("llm_price_versions")
