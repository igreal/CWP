"""CWP10: tickets — reporting: campos estructurados, SLA (calendarios, políticas,
pausas e incumplimiento), vínculos, imputaciones, CSAT y notas internas.

Revision ID: 039_tickets_reporting
Revises: 038_tickets
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "039_tickets_reporting"
down_revision: Union[str, None] = "038_tickets"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

POLICY = "cwp_tenant_isolation"

NEW_TABLES = [
    "ticket_calendars",
    "ticket_sla_policies",
    "ticket_links",
    "ticket_time_entries",
]
ALL_TABLES = NEW_TABLES + ["tickets", "ticket_projects", "ticket_comments"]


def _rls(bind) -> None:
    if not bind.dialect.name.startswith("postgres"):
        return
    cond = ("(current_setting('app.bypass_rls', true) = 'on' "
            "OR tenant_id::text = current_setting('app.tenant_id', true))")
    for table in ALL_TABLES:
        bind.execute(sa.text(
            "DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cwp_app') "
            f"THEN GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO cwp_app; END IF; END $$;"))
        bind.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"DROP POLICY IF EXISTS {POLICY} ON {table}"))
        bind.execute(sa.text(f"CREATE POLICY {POLICY} ON {table} USING {cond} WITH CHECK {cond}"))


DEFAULT_CATALOGS = {
    "categorias": {},
    "servicios": [],
    "canales": ["consola", "correo", "telefono", "monitorizacion", "agente", "api"],
    "impactos": ["alto", "medio", "bajo"],
    "urgencias": ["alta", "media", "baja"],
    "causas_raiz": [],
    "codigos_resolucion": ["solucionado", "workaround", "duplicado",
                           "no_reproducible", "cancelado_por_solicitante", "derivado"],
    "motivos_reapertura": ["no_resuelto", "regresion", "incompleto", "nueva_informacion"],
}


def upgrade() -> None:
    # ── nuevas tablas ──
    op.create_table(
        "ticket_calendars",
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("name", sa.Unicode(120), nullable=False),
        sa.Column("timezone", sa.String(60), nullable=False, server_default="Europe/Madrid"),
        sa.Column("schedule", PortableJSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "ticket_sla_policies",
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("project_id", GUID(), sa.ForeignKey("ticket_projects.id", ondelete="CASCADE"), nullable=True),
        sa.Column("priority", sa.String(12), nullable=False),
        sa.Column("service", sa.Unicode(120), nullable=True),
        sa.Column("client", sa.Unicode(120), nullable=True),
        sa.Column("calendar_id", GUID(), sa.ForeignKey("ticket_calendars.id", ondelete="SET NULL"), nullable=True),
        sa.Column("response_min", sa.Integer, nullable=True),
        sa.Column("resolution_min", sa.Integer, nullable=True),
        sa.Column("warn_pct", sa.Integer, nullable=False, server_default="75"),
        sa.Column("escalate_pct", sa.Integer, nullable=False, server_default="90"),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_ticket_sla_policies_project", "ticket_sla_policies", ["project_id"])
    op.create_index("ix_ticket_sla_policies_priority", "ticket_sla_policies", ["priority"])
    op.create_table(
        "ticket_links",
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("from_id", GUID(), sa.ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("to_id", GUID(), sa.ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False, server_default="relacionada"),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("tenant_id", "from_id", "to_id", "kind", name="uq_ticket_links_rel"),
    )
    op.create_index("ix_ticket_links_from", "ticket_links", ["from_id"])
    op.create_index("ix_ticket_links_to", "ticket_links", ["to_id"])
    op.create_table(
        "ticket_time_entries",
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("ticket_id", GUID(), sa.ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_label", sa.Unicode(200), nullable=False, server_default=""),
        sa.Column("minutes", sa.Integer, nullable=False),
        sa.Column("note", sa.UnicodeText, nullable=True),
        sa.Column("cost_center", sa.Unicode(60), nullable=True),
        sa.Column("spent_at", sa.DateTime, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_ticket_time_entries_ticket", "ticket_time_entries", ["ticket_id"])

    # ── proyectos: catálogos y ventana de reapertura ──
    op.add_column("ticket_projects", sa.Column("catalogs", PortableJSON, nullable=False,
                                             server_default=sa.text(f"'{__import__('json').dumps(DEFAULT_CATALOGS, ensure_ascii=False)}'")))
    op.add_column("ticket_projects", sa.Column("reopen_window_days", sa.Integer, nullable=False, server_default="30"))
    op.add_column("ticket_projects", sa.Column("default_calendar_id", GUID(), nullable=True))
    op.create_foreign_key("fk_ticket_projects_calendar", "ticket_projects", "ticket_calendars",
                          ["default_calendar_id"], ["id"], ondelete="SET NULL")

    # ── tickets: campos estructurados, hitos, SLA y CSAT ──
    for col in (
        sa.Column("category", sa.Unicode(120), nullable=True),
        sa.Column("subcategory", sa.Unicode(120), nullable=True),
        sa.Column("service", sa.Unicode(120), nullable=True),
        sa.Column("channel", sa.String(24), nullable=True, server_default="consola"),
        sa.Column("impact", sa.String(12), nullable=True),
        sa.Column("urgency", sa.String(12), nullable=True),
        sa.Column("root_cause", sa.Unicode(120), nullable=True),
        sa.Column("resolution_code", sa.String(40), nullable=True),
        sa.Column("reopen_reason", sa.String(40), nullable=True),
        sa.Column("reopen_mode", sa.String(12), nullable=True),
        sa.Column("client", sa.Unicode(120), nullable=True),
        sa.Column("provider", sa.Unicode(120), nullable=True),
        sa.Column("location", sa.Unicode(120), nullable=True),
        sa.Column("cost_center", sa.Unicode(60), nullable=True),
        sa.Column("requester_tz", sa.String(60), nullable=True),
        sa.Column("assignee_tz", sa.String(60), nullable=True),
        sa.Column("first_response_at", sa.DateTime, nullable=True),
        sa.Column("first_assigned_at", sa.DateTime, nullable=True),
        sa.Column("closed_at", sa.DateTime, nullable=True),
        sa.Column("reopened_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("sla_paused_at", sa.DateTime, nullable=True),
        sa.Column("pause_seconds", sa.Integer, nullable=False, server_default="0"),
        sa.Column("pause_work_seconds", sa.Integer, nullable=False, server_default="0"),
        sa.Column("sla_response_due", sa.DateTime, nullable=True),
        sa.Column("sla_resolution_due", sa.DateTime, nullable=True),
        sa.Column("sla_response_target_min", sa.Integer, nullable=True),
        sa.Column("sla_resolution_target_min", sa.Integer, nullable=True),
        sa.Column("sla_response_target_min_orig", sa.Integer, nullable=True),
        sa.Column("sla_resolution_target_min_orig", sa.Integer, nullable=True),
        sa.Column("sla_response_breached", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("sla_resolution_breached", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("sla_breach_reason", sa.Unicode(300), nullable=True),
        sa.Column("csat_score", sa.Integer, nullable=True),
        sa.Column("csat_comment", sa.UnicodeText, nullable=True),
        sa.Column("csat_at", sa.DateTime, nullable=True),
        sa.Column("parent_id", GUID(), nullable=True),
    ):
        op.add_column("tickets", col)
    op.create_foreign_key("fk_tickets_parent", "tickets", "tickets", ["parent_id"], ["id"], ondelete="SET NULL")
    for idx, cols in (
        ("ix_tickets_category", ["category"]),
        ("ix_tickets_service", ["service"]),
        ("ix_tickets_channel", ["channel"]),
        ("ix_tickets_client", ["client"]),
        ("ix_tickets_provider", ["provider"]),
        ("ix_tickets_parent", ["parent_id"]),
    ):
        op.create_index(idx, "tickets", cols)

    # ── comentarios: nota interna (no cuenta como respuesta pública) ──
    op.add_column("ticket_comments", sa.Column("internal", sa.Boolean, nullable=False, server_default=sa.false()))

    # ── workflows existentes: añade «en_espera» (pausa de SLA) si no hay estado de pausa ──
    op.execute(sa.text(
        "UPDATE ticket_projects SET workflow = jsonb_set(workflow, '{estados}', "
        "(workflow->'estados') || '[{\"id\":\"en_espera\",\"nombre\":\"En espera\",\"grupo\":\"pausa\"}]'::jsonb) "
        "WHERE NOT EXISTS (SELECT 1 FROM jsonb_array_elements(workflow->'estados') e "
        "WHERE e->>'grupo' = 'pausa')"))

    _rls(op.get_bind())


def downgrade() -> None:
    op.drop_column("ticket_comments", "internal")
    for idx in ("ix_tickets_parent", "ix_tickets_provider", "ix_tickets_client",
                "ix_tickets_channel", "ix_tickets_service", "ix_tickets_category"):
        op.drop_index(idx, table_name="tickets")
    op.drop_constraint("fk_tickets_parent", "tickets", type_="foreignkey")
    for col in (
        "parent_id", "csat_at", "csat_comment", "csat_score", "sla_breach_reason",
        "sla_resolution_breached", "sla_response_breached", "sla_resolution_target_min_orig",
        "sla_response_target_min_orig", "sla_resolution_target_min", "sla_response_target_min",
        "sla_resolution_due", "sla_response_due", "pause_seconds", "pause_work_seconds", "sla_paused_at",
        "reopened_count", "closed_at", "first_assigned_at", "first_response_at",
        "assignee_tz", "requester_tz", "cost_center", "location", "provider", "client",
        "reopen_mode", "reopen_reason", "resolution_code", "root_cause",
        "urgency", "impact", "channel", "service", "subcategory", "category",
    ):
        op.drop_column("tickets", col)
    op.drop_constraint("fk_ticket_projects_calendar", "ticket_projects", type_="foreignkey")
    op.drop_column("ticket_projects", "default_calendar_id")
    op.drop_column("ticket_projects", "reopen_window_days")
    op.drop_column("ticket_projects", "catalogs")
    op.drop_table("ticket_time_entries")
    op.drop_table("ticket_links")
    op.drop_table("ticket_sla_policies")
    op.drop_table("ticket_calendars")
