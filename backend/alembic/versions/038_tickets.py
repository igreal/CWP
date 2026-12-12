"""CWP10: tickets — proyectos, tickets, sprints, comentarios, historial, adjuntos y automatismos.

Revision ID: 038_tickets
Revises: 037_salas
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "038_tickets"
down_revision: Union[str, None] = "037_salas"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

POLICY = "cwp_tenant_isolation"

DEFAULT_WORKFLOW = {
    "estados": [
        {"id": "pendiente", "nombre": "Pendiente", "grupo": "abierto"},
        {"id": "en_curso", "nombre": "En curso", "grupo": "abierto"},
        {"id": "en_revision", "nombre": "En revisión", "grupo": "abierto"},
        {"id": "resuelto", "nombre": "Resuelto", "grupo": "hecho"},
        {"id": "cerrado", "nombre": "Cerrado", "grupo": "hecho"},
    ],
    "transiciones": [],
    "estado_inicial": "pendiente",
}

TABLES = [
    "ticket_projects",
    "ticket_sprints",
    "tickets",
    "ticket_comments",
    "ticket_events",
    "ticket_attachments",
    "ticket_automations",
]


def _rls(bind) -> None:
    if not bind.dialect.name.startswith("postgres"):
        return
    cond = ("(current_setting('app.bypass_rls', true) = 'on' "
            "OR tenant_id::text = current_setting('app.tenant_id', true))")
    for table in TABLES:
        bind.execute(sa.text(
            "DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cwp_app') "
            f"THEN GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO cwp_app; END IF; END $$;"))
        bind.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"DROP POLICY IF EXISTS {POLICY} ON {table}"))
        bind.execute(sa.text(f"CREATE POLICY {POLICY} ON {table} USING {cond} WITH CHECK {cond}"))


def upgrade() -> None:
    op.create_table(
        "ticket_projects",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("department_id", GUID(), sa.ForeignKey("departments.id", ondelete="CASCADE"), nullable=True, index=True),
        sa.Column("key", sa.String(16), nullable=False, index=True),
        sa.Column("name", sa.Unicode(200), nullable=False),
        sa.Column("description", sa.UnicodeText(), nullable=True),
        sa.Column("lead_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("workflow", PortableJSON(), nullable=False),
        sa.Column("next_seq", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "key", name="uq_ticket_projects_tenant_key"),
    )
    op.create_table(
        "ticket_sprints",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("project_id", GUID(), sa.ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.Unicode(200), nullable=False),
        sa.Column("goal", sa.UnicodeText(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="futuro", index=True),
        sa.Column("starts_at", sa.DateTime(), nullable=True),
        sa.Column("ends_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "tickets",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("code", sa.String(32), nullable=False, index=True),
        sa.Column("project_id", GUID(), sa.ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("type", sa.String(16), nullable=False, server_default="tarea", index=True),
        sa.Column("title", sa.Unicode(300), nullable=False),
        sa.Column("description", sa.UnicodeText(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pendiente", index=True),
        sa.Column("priority", sa.String(12), nullable=False, server_default="normal", index=True),
        sa.Column("points", sa.Float(), nullable=True),
        sa.Column("labels", PortableJSON(), nullable=False),
        sa.Column("watchers", PortableJSON(), nullable=False),
        sa.Column("rank", sa.Float(), nullable=False, server_default="0", index=True),
        sa.Column("assignee_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("assignee_agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("assignee_label", sa.Unicode(200), nullable=False, server_default=""),
        sa.Column("reporter_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reporter_agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reporter_label", sa.Unicode(200), nullable=False, server_default=""),
        sa.Column("sprint_id", GUID(), sa.ForeignKey("ticket_sprints.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("epic_id", GUID(), sa.ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("due_at", sa.DateTime(), nullable=True),
        sa.Column("source", sa.String(16), nullable=False, server_default="cwp"),
        sa.Column("external_ref", sa.Unicode(120), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now(), index=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("tenant_id", "code", name="uq_tickets_tenant_code"),
    )
    op.create_table(
        "ticket_comments",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("ticket_id", GUID(), sa.ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("author_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("author_agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("author_label", sa.Unicode(200), nullable=False, server_default=""),
        sa.Column("body", sa.UnicodeText(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "ticket_events",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("ticket_id", GUID(), sa.ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("actor_kind", sa.String(12), nullable=False, server_default="sistema"),
        sa.Column("actor_label", sa.Unicode(200), nullable=False, server_default="CWP"),
        sa.Column("field", sa.String(40), nullable=True),
        sa.Column("old_value", sa.UnicodeText(), nullable=True),
        sa.Column("new_value", sa.UnicodeText(), nullable=True),
        sa.Column("text", sa.UnicodeText(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "ticket_attachments",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("ticket_id", GUID(), sa.ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("file_ref", sa.Unicode(500), nullable=False),
        sa.Column("filename", sa.Unicode(300), nullable=False),
        sa.Column("content_type", sa.String(120), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("uploaded_by_label", sa.Unicode(200), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "ticket_automations",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("project_id", GUID(), sa.ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.Unicode(200), nullable=False),
        sa.Column("trigger", sa.String(24), nullable=False, server_default="al_crear"),
        sa.Column("conditions", PortableJSON(), nullable=False),
        sa.Column("actions", PortableJSON(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    _rls(op.get_bind())


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
