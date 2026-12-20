"""CWP10: tickets — colas guardadas (JSM queues), equipos de asignación y
automatismos programados.

- ``ticket_queues``: filtros nombrados por proyecto («sin asignar», «SLA
  incumplido»…) evaluados en SQL por la API.
- ``ticket_groups`` + ``ticket_group_members``: equipos de asignación con
  estrategia (round_robin · menos_carga · aleatorio · capacidad · por_skill).
- ``ticket_automations``: + ``match`` (todas/cualquiera), ``schedule_min``
  (trigger programado) y ``last_run_at`` (cursor del barrido del ticker).

Revision ID: 042_tickets_colas_grupos
Revises: 041_ticket_events_kind_idx
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "042_tickets_colas_grupos"
down_revision: Union[str, None] = "041_ticket_events_kind_idx"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

POLICY = "cwp_tenant_isolation"
NEW_TABLES = ["ticket_queues", "ticket_groups", "ticket_group_members"]


def _rls(bind) -> None:
    if not bind.dialect.name.startswith("postgres"):
        return
    cond = ("(current_setting('app.bypass_rls', true) = 'on' "
            "OR tenant_id::text = current_setting('app.tenant_id', true))")
    for table in NEW_TABLES:
        bind.execute(sa.text(
            "DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cwp_app') "
            f"THEN GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO cwp_app; END IF; END $$;"))
        bind.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"DROP POLICY IF EXISTS {POLICY} ON {table}"))
        bind.execute(sa.text(f"CREATE POLICY {POLICY} ON {table} USING {cond} WITH CHECK {cond}"))


def upgrade() -> None:
    op.create_table(
        "ticket_queues",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("project_id", GUID(), sa.ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.Unicode(120), nullable=False),
        sa.Column("filters", PortableJSON(), nullable=False, server_default="{}"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("builtin", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "ticket_groups",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("project_id", GUID(), sa.ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.Unicode(120), nullable=False),
        sa.Column("strategy", sa.String(24), nullable=False, server_default="round_robin"),
        sa.Column("last_member_idx", sa.Integer(), nullable=False, server_default="-1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "ticket_group_members",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("group_id", GUID(), sa.ForeignKey("ticket_groups.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("user_id", GUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=True, index=True),
        sa.Column("label", sa.Unicode(200), nullable=False, server_default=""),
        sa.Column("skills", PortableJSON(), nullable=False, server_default="[]"),
        sa.Column("max_open", sa.Integer(), nullable=True),
    )

    with op.batch_alter_table("ticket_automations") as b:
        b.add_column(sa.Column("match", sa.String(8), nullable=False, server_default="todas"))
        b.add_column(sa.Column("schedule_min", sa.Integer(), nullable=True))
        b.add_column(sa.Column("last_run_at", sa.DateTime(), nullable=True))

    _rls(op.get_bind())


def downgrade() -> None:
    with op.batch_alter_table("ticket_automations") as b:
        b.drop_column("last_run_at")
        b.drop_column("schedule_min")
        b.drop_column("match")
    op.drop_table("ticket_group_members")
    op.drop_table("ticket_groups")
    op.drop_table("ticket_queues")
