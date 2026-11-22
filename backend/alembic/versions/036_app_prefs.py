"""CWP10: organización personal de apps de departamento (favoritos + carpeta).

Revision ID: 036_app_prefs
Revises: 035_department_apps
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID

revision: str = "036_app_prefs"
down_revision: Union[str, None] = "035_department_apps"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "department_app_prefs"
POLICY = "cwp_tenant_isolation"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("app_id", GUID(), sa.ForeignKey("department_apps.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("user_id", GUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("favorite", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("folder", sa.Unicode(120), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("app_id", "user_id", name="uq_department_app_pref"),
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
