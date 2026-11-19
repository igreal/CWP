"""CWP10 · Agent Workspace: artefactos compartidos, acciones con confirmación y MCP Apps.

- ``workspace_artifacts`` / ``workspace_artifact_versions``: documentos vivos por conversación
  con historial completo de versiones.
- ``workspace_actions``: escrituras pendientes de confirmación (riesgo, decisión, resultado).
- ALTER ``mcp_tools.ui_resource_uri``: pantalla ``ui://`` declarada por la tool (MCP Apps).

Revision ID: 033_agent_workspace
Revises: 032_gobernanza
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "033_agent_workspace"
down_revision: Union[str, None] = "032_gobernanza"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABLES = ("workspace_artifacts", "workspace_artifact_versions", "workspace_actions")
POLICY = "cwp_tenant_isolation"


def _tenant_col() -> sa.Column:
    return sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                     nullable=False, index=True)


def upgrade() -> None:
    op.add_column("mcp_tools", sa.Column("ui_resource_uri", sa.String(300), nullable=True))
    op.create_table(
        "workspace_artifacts",
        sa.Column("id", GUID(), primary_key=True),
        _tenant_col(),
        sa.Column("session_id", GUID(), sa.ForeignKey("conversation_sessions.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("kind", sa.String(32), nullable=False, server_default="markdown"),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.UnicodeText(), nullable=False, server_default=""),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_by", sa.String(120), nullable=False),
        sa.Column("updated_by", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "workspace_artifact_versions",
        sa.Column("id", GUID(), primary_key=True),
        _tenant_col(),
        sa.Column("artifact_id", GUID(), sa.ForeignKey("workspace_artifacts.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content", sa.UnicodeText(), nullable=False, server_default=""),
        sa.Column("author", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "workspace_actions",
        sa.Column("id", GUID(), primary_key=True),
        _tenant_col(),
        sa.Column("session_id", GUID(), sa.ForeignKey("conversation_sessions.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("user_id", GUID(), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("origin", sa.String(16), nullable=False, server_default="ui"),
        sa.Column("server_slug", sa.String(80), nullable=False),
        sa.Column("tool_name", sa.String(120), nullable=False),
        sa.Column("arguments", PortableJSON, nullable=False, server_default="{}"),
        sa.Column("governance", sa.String(32), nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False),
        sa.Column("risk_reasons", PortableJSON, nullable=False, server_default="[]"),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending", index=True),
        sa.Column("result", PortableJSON, nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
    )
    bind = op.get_bind()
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
    op.drop_table("workspace_actions")
    op.drop_table("workspace_artifact_versions")
    op.drop_table("workspace_artifacts")
    op.drop_column("mcp_tools", "ui_resource_uri")
