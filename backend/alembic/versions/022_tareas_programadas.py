"""Tareas programadas: estado de ejecución por agente y tarea (con RLS por empresa).

Revision ID: 022_tareas_programadas
Revises: 021_multiempresa
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID

revision: str = "022_tareas_programadas"
down_revision: Union[str, None] = "021_multiempresa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "agent_schedule_states"
POLICY = "cwp_tenant_isolation"


def upgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table(TABLE):
        op.create_table(
            TABLE,
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("trigger_id", sa.String(80), nullable=False),
            sa.Column("last_fired_at", sa.DateTime(), nullable=True),
            sa.Column("last_run_at", sa.DateTime(), nullable=True),
            sa.Column("last_status", sa.String(20), nullable=True),
            sa.Column("last_error", sa.UnicodeText(), nullable=True),
            sa.Column("last_session_id", GUID(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("tenant_id", "agent_id", "trigger_id", name="uq_agent_schedule_state"),
        )
    elif "last_run_at" not in {c["name"] for c in sa.inspect(bind).get_columns(TABLE)}:
        op.add_column(TABLE, sa.Column("last_run_at", sa.DateTime(), nullable=True))
    if bind.dialect.name.startswith("postgres"):
        cond = (
            "(current_setting('app.bypass_rls', true) = 'on' "
            "OR tenant_id::text = current_setting('app.tenant_id', true))"
        )
        bind.execute(sa.text(
            "DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cwp_app') "
            f"THEN GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLE} TO cwp_app; END IF; END $$;"
        ))
        bind.execute(sa.text(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"DROP POLICY IF EXISTS {POLICY} ON {TABLE}"))
        bind.execute(sa.text(f"CREATE POLICY {POLICY} ON {TABLE} USING {cond} WITH CHECK {cond}"))


def downgrade() -> None:
    op.drop_table(TABLE)
