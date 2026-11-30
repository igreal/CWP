"""CWP10: salas de discusión (chat + enjambre en el bus + documento del lienzo).

Revision ID: 037_salas
Revises: 036_app_prefs
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "037_salas"
down_revision: Union[str, None] = "036_app_prefs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "discussion_rooms"
POLICY = "cwp_tenant_isolation"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("department_id", GUID(), sa.ForeignKey("departments.id", ondelete="CASCADE"), nullable=True, index=True),
        sa.Column("session_id", GUID(), sa.ForeignKey("conversation_sessions.id", ondelete="CASCADE"), nullable=False, unique=True, index=True),
        sa.Column("channel_slug", sa.String(80), nullable=False, index=True),
        sa.Column("doc_artifact_id", GUID(), sa.ForeignKey("workspace_artifacts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("moderador_slug", sa.String(80), nullable=False),
        sa.Column("miembros", PortableJSON(), nullable=False),
        sa.Column("modo_edicion", sa.String(16), nullable=False, server_default="propuestas"),
        sa.Column("status", sa.String(16), nullable=False, server_default="abierta"),
        sa.Column("titulo", sa.Unicode(200), nullable=True),
        sa.Column("created_by_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    bind = op.get_bind()
    if bind.dialect.name.startswith("postgres"):
        cond = ("(current_setting('app.bypass_rls', true) = 'on' "
                "OR tenant_id::text = current_setting('app.tenant_id', true))")
        bind.execute(sa.text(
            "DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cwp_app') "
            f"THEN GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLE} TO cwp_app; END IF; END $$;"))
        bind.execute(sa.text(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"DROP POLICY IF EXISTS {POLICY} ON {TABLE}"))
        bind.execute(sa.text(f"CREATE POLICY {POLICY} ON {TABLE} USING {cond} WITH CHECK {cond}"))


def downgrade() -> None:
    op.drop_table(TABLE)
