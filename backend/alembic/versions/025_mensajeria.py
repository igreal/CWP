"""CWP 3.2: mensajería entre agentes (bus supervisado) y bandeja de avisos, con RLS por empresa.

Revision ID: 025_mensajeria
Revises: 024_spider
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "025_mensajeria"
down_revision: Union[str, None] = "024_spider"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

POLICY = "cwp_tenant_isolation"
TABLES = ("agent_bus_channels", "agent_bus_messages", "agent_notices")


def _tenant():
    return sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("agent_bus_channels"):
        op.create_table(
            "agent_bus_channels",
            sa.Column("id", GUID(), primary_key=True),
            _tenant(),
            sa.Column("slug", sa.String(80), nullable=False, index=True),
            sa.Column("name", sa.Unicode(200), nullable=False),
            sa.Column("description", sa.UnicodeText(), nullable=True),
            sa.Column("subscribers", PortableJSON(), nullable=False),
            sa.Column("requires_approval", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("paused", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_by_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("tenant_id", "slug", name="uq_bus_channels_tenant_slug"),
        )
    if not insp.has_table("agent_bus_messages"):
        op.create_table(
            "agent_bus_messages",
            sa.Column("id", GUID(), primary_key=True),
            _tenant(),
            sa.Column("code", sa.String(24), nullable=False, index=True),
            sa.Column("channel", sa.String(80), nullable=True, index=True),
            sa.Column("sender_kind", sa.String(12), nullable=False),
            sa.Column("sender_ref", sa.String(80), nullable=True, index=True),
            sa.Column("sender_label", sa.Unicode(200), nullable=False),
            sa.Column("recipient", sa.String(80), nullable=True, index=True),
            sa.Column("kind", sa.String(16), nullable=False),
            sa.Column("subject", sa.Unicode(300), nullable=True),
            sa.Column("body", sa.UnicodeText(), nullable=False),
            sa.Column("data", PortableJSON(), nullable=True),
            sa.Column("thread_id", sa.String(40), nullable=False, index=True),
            sa.Column("reply_to_id", GUID(), nullable=True, index=True),
            sa.Column("priority", sa.String(8), nullable=False),
            sa.Column("status", sa.String(24), nullable=False, index=True),
            sa.Column("deliveries", PortableJSON(), nullable=False),
            sa.Column("hops", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("held_reason", sa.Unicode(400), nullable=True),
            sa.Column("history", PortableJSON(), nullable=False),
            sa.Column("sender_session_id", GUID(), nullable=True),
            sa.Column("expires_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, index=True),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("delivered_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("tenant_id", "code", name="uq_bus_messages_tenant_code"),
        )
    if not insp.has_table("agent_notices"):
        op.create_table(
            "agent_notices",
            sa.Column("id", GUID(), primary_key=True),
            _tenant(),
            sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True),
            sa.Column("user_id", GUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True),
            sa.Column("routing", PortableJSON(), nullable=False),
            sa.Column("kind", sa.String(16), nullable=False, index=True),
            sa.Column("severity", sa.String(12), nullable=False),
            sa.Column("source", sa.String(12), nullable=False),
            sa.Column("title", sa.Unicode(300), nullable=False),
            sa.Column("body", sa.UnicodeText(), nullable=True),
            sa.Column("link", PortableJSON(), nullable=True),
            sa.Column("requires_reply", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("reply", sa.UnicodeText(), nullable=True),
            sa.Column("replied_at", sa.DateTime(), nullable=True),
            sa.Column("correlation_id", sa.String(80), nullable=True, index=True),
            sa.Column("dedupe_key", sa.String(160), nullable=True, index=True),
            sa.Column("read_at", sa.DateTime(), nullable=True),
            sa.Column("archived_at", sa.DateTime(), nullable=True),
            sa.Column("resolved_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, index=True),
        )
    if bind.dialect.name.startswith("postgres"):
        # Búsquedas dentro del documento (datos del mensaje y entregas por agente).
        bind.execute(sa.text(
            "CREATE INDEX IF NOT EXISTS ix_bus_messages_data_gin ON agent_bus_messages USING gin (data jsonb_path_ops)"
        ))
        bind.execute(sa.text(
            "CREATE INDEX IF NOT EXISTS ix_bus_messages_deliveries_gin "
            "ON agent_bus_messages USING gin (deliveries jsonb_path_ops)"
        ))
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
