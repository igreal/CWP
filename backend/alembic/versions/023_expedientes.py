"""Orquestación: expedientes, pasos (delegaciones) y eventos, con RLS por empresa.

Revision ID: 023_expedientes
Revises: 022_tareas_programadas
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "023_expedientes"
down_revision: Union[str, None] = "022_tareas_programadas"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

POLICY = "cwp_tenant_isolation"
TABLES = ("cases", "case_steps", "case_events")


def _tenant():
    return sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("cases"):
        op.create_table(
            "cases",
            sa.Column("id", GUID(), primary_key=True),
            _tenant(),
            sa.Column("code", sa.String(32), nullable=False, index=True),
            sa.Column("title", sa.Unicode(300), nullable=False),
            sa.Column("description", sa.UnicodeText(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, index=True),
            sa.Column("priority", sa.String(12), nullable=False),
            sa.Column("origin_kind", sa.String(20), nullable=False),
            sa.Column("origin_ref", sa.Unicode(300), nullable=True),
            sa.Column("owner_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True),
            sa.Column("created_by_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_by_agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
            sa.Column("process_id", GUID(), sa.ForeignKey("org_processes.id", ondelete="SET NULL"), nullable=True),
            sa.Column("due_at", sa.DateTime(), nullable=True),
            sa.Column("token_budget", sa.Integer(), nullable=True),
            sa.Column("tokens_used", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("result", sa.UnicodeText(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("closed_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("tenant_id", "code", name="uq_cases_tenant_code"),
        )
    if not insp.has_table("case_steps"):
        op.create_table(
            "case_steps",
            sa.Column("id", GUID(), primary_key=True),
            _tenant(),
            sa.Column("case_id", GUID(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("parent_step_id", GUID(), sa.ForeignKey("case_steps.id", ondelete="CASCADE"), nullable=True, index=True),
            sa.Column("depth", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("assignee_agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True),
            sa.Column("assignee_position_id", GUID(), sa.ForeignKey("org_positions.id", ondelete="SET NULL"), nullable=True, index=True),
            sa.Column("assignee_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True),
            sa.Column("assignee_label", sa.Unicode(200), nullable=False, server_default=""),
            sa.Column("request", sa.UnicodeText(), nullable=False),
            sa.Column("expected", sa.UnicodeText(), nullable=True),
            sa.Column("due_at", sa.DateTime(), nullable=True),
            sa.Column("requested_by_label", sa.Unicode(200), nullable=True),
            sa.Column("requested_by_agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
            sa.Column("requested_by_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, index=True),
            sa.Column("result", sa.UnicodeText(), nullable=True),
            sa.Column("error", sa.UnicodeText(), nullable=True),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("session_id", GUID(), sa.ForeignKey("conversation_sessions.id", ondelete="SET NULL"), nullable=True, index=True),
            sa.Column("review_required", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("reviewer_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True),
            sa.Column("review_decision", sa.String(20), nullable=True),
            sa.Column("review_note", sa.UnicodeText(), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("started_at", sa.DateTime(), nullable=True),
            sa.Column("finished_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
    if not insp.has_table("case_events"):
        op.create_table(
            "case_events",
            sa.Column("id", GUID(), primary_key=True),
            _tenant(),
            sa.Column("case_id", GUID(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("step_id", GUID(), sa.ForeignKey("case_steps.id", ondelete="SET NULL"), nullable=True, index=True),
            sa.Column("kind", sa.String(24), nullable=False),
            sa.Column("actor_kind", sa.String(12), nullable=False),
            sa.Column("actor_label", sa.Unicode(200), nullable=False),
            sa.Column("text", sa.UnicodeText(), nullable=True),
            sa.Column("data", PortableJSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
    if bind.dialect.name.startswith("postgres"):
        cond = (
            "(current_setting('app.bypass_rls', true) = 'on' "
            "OR tenant_id::text = current_setting('app.tenant_id', true))"
        )
        for table in TABLES:
            bind.execute(sa.text(
                "DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cwp_app') "
                f"THEN GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO cwp_app; END IF; END $$;"
            ))
            bind.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
            bind.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
            bind.execute(sa.text(f"DROP POLICY IF EXISTS {POLICY} ON {table}"))
            bind.execute(sa.text(f"CREATE POLICY {POLICY} ON {table} USING {cond} WITH CHECK {cond}"))


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
