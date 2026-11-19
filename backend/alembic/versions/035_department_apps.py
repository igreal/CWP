"""CWP10 · F2: apps de departamento (pantallas promovidas con doble firma).

Revision ID: 035_department_apps
Revises: 034_workspace_office
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "035_department_apps"
down_revision: Union[str, None] = "034_workspace_office"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "department_apps"
POLICY = "cwp_tenant_isolation"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("department_id", GUID(), sa.ForeignKey("departments.id", ondelete="CASCADE"), nullable=True, index=True),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.Unicode(120), nullable=False),
        sa.Column("description", sa.UnicodeText(), nullable=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("spec", PortableJSON, nullable=False, server_default="{}"),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft", index=True),
        sa.Column("created_by", GUID(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("approved_by", GUID(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("decision_note", sa.UnicodeText(), nullable=True),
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
