"""CWP 5.0 · departamentos, identidad visual, cuotas 24/7, paquetes .cwpkg y catálogo MCP.

- ``departments`` por empresa (uno por defecto: «General») y ``department_id`` en los datos
  de departamento. Los datos existentes pasan al departamento por defecto de su empresa.
- Conocimiento (``knowledge_areas``/``knowledge_docs``): department_id NULL = general de la empresa.
  Los datos existentes de conocimiento quedan como generales.
- Mensajería: ``bus_messages.target_department_id`` para mensajes entre departamentos.
- Unicidad por departamento (dos departamentos pueden tener un agente DW-01).
- Membresías: departamento único y nivel (company_admin · dept_admin · user).
- Empresa: logo, color de marca y cuotas del runtime.
- Postgres: RLS de empresa en ``departments`` y política RESTRICTIVE de departamento.

Revision ID: 027_departamentos
Revises: 026_procesos_vivo
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "027_departamentos"
down_revision: Union[str, None] = "026_procesos_vivo"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

APP_ROLE = "cwp_app"
TENANT_POLICY = "cwp_tenant_isolation"
DEPT_POLICY = "cwp_department_isolation"

STRICT_TABLES = [
    "agents", "skills", "skill_areas", "conversation_sessions", "agent_runs", "inbox_items", "cases",
    "agent_bus_channels", "agent_notices", "agent_schedule_states", "org_units", "org_positions", "org_people",
    "org_processes", "discovery_campaigns", "llm_usage_events",
]
SHARED_TABLES = ["knowledge_areas", "knowledge_docs"]
ROUTED_TABLES = ["agent_bus_messages"]

# (tabla, columna, nombre antiguo, nombre nuevo)
PER_DEPT_UNIQUE = [
    ("agents", "slug", "uq_agents_tenant_slug", "uq_agents_dept_slug"),
    ("skills", "slug", "uq_skills_tenant_slug", "uq_skills_dept_slug"),
    ("skill_areas", "path", "uq_skill_areas_tenant_path", "uq_skill_areas_dept_path"),
    ("org_units", "slug", "uq_org_units_tenant_slug", "uq_org_units_dept_slug"),
    ("org_positions", "code", "uq_org_positions_tenant_code", "uq_org_positions_dept_code"),
    ("org_processes", "code", "uq_org_processes_tenant_code", "uq_org_processes_dept_code"),
    ("knowledge_areas", "slug", "uq_knowledge_areas_tenant_slug", "uq_knowledge_areas_dept_slug"),
    ("knowledge_docs", "slug", "uq_knowledge_docs_tenant_slug", "uq_knowledge_docs_dept_slug"),
    ("agent_bus_channels", "slug", "uq_bus_channels_tenant_slug", "uq_bus_channels_dept_slug"),
]


def _insp():
    return sa.inspect(op.get_bind())


def _has_table(t: str) -> bool:
    return _insp().has_table(t)


def _cols(t: str) -> set[str]:
    return {c["name"] for c in _insp().get_columns(t)}


def upgrade() -> None:
    bind = op.get_bind()
    pg = bind.dialect.name.startswith("postgres")

    # ── departamentos
    if not _has_table("departments"):
        op.create_table(
            "departments",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("slug", sa.String(63), nullable=False, index=True),
            sa.Column("name", sa.Unicode(200), nullable=False),
            sa.Column("color", sa.String(9), nullable=False, server_default="#3D5AFE"),
            sa.Column("label", sa.Unicode(40), nullable=True),
            sa.Column("description", sa.UnicodeText(), nullable=True),
            sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("settings", PortableJSON(), nullable=False, server_default="{}"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("tenant_id", "slug", name="uq_departments_tenant_slug"),
        )

    # ── empresa: identidad visual y cuotas
    tcols = _cols("tenants")
    for name, col in [
        ("logo", sa.Column("logo", sa.UnicodeText(), nullable=True)),
        ("brand_color", sa.Column("brand_color", sa.String(9), nullable=True)),
        ("max_concurrent_agents", sa.Column("max_concurrent_agents", sa.Integer(), nullable=True)),
        ("daily_llm_budget_cents", sa.Column("daily_llm_budget_cents", sa.Integer(), nullable=True)),
        ("agents_paused", sa.Column("agents_paused", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("paused_reason", sa.Column("paused_reason", sa.Unicode(300), nullable=True)),
        ("paused_until", sa.Column("paused_until", sa.DateTime(), nullable=True)),
    ]:
        if name not in tcols:
            op.add_column("tenants", col)

    # ── membresías
    mcols = _cols("tenant_memberships")
    if "department_id" not in mcols:
        op.add_column("tenant_memberships", sa.Column(
            "department_id", GUID(), sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True))
        op.create_index("ix_tenant_memberships_department_id", "tenant_memberships", ["department_id"])
    if "level" not in mcols:
        op.add_column("tenant_memberships", sa.Column("level", sa.String(20), nullable=False, server_default="user"))

    # ── tareas de tipo evento MCP: huella del último resultado
    if _has_table("agent_schedule_states") and "cursor" not in _cols("agent_schedule_states"):
        op.add_column("agent_schedule_states", sa.Column("cursor", sa.UnicodeText(), nullable=True))

    # ── department_id en los datos
    for table in STRICT_TABLES + SHARED_TABLES + ROUTED_TABLES:
        if not _has_table(table) or "department_id" in _cols(table):
            continue
        op.add_column(table, sa.Column(
            "department_id", GUID(), sa.ForeignKey("departments.id", ondelete="CASCADE"), nullable=True))
        op.create_index(f"ix_{table}_department_id", table, ["department_id"])
    for table in ROUTED_TABLES:
        if _has_table(table) and "target_department_id" not in _cols(table):
            op.add_column(table, sa.Column(
                "target_department_id", GUID(), sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True))
            op.create_index(f"ix_{table}_target_department_id", table, ["target_department_id"])

    # ── un departamento por defecto por empresa y relleno de datos existentes
    now = datetime.utcnow()
    tenants = bind.execute(sa.text("SELECT id FROM tenants")).fetchall()
    for (tid,) in tenants:
        existing = bind.execute(
            sa.text("SELECT id FROM departments WHERE tenant_id = :t ORDER BY is_default DESC LIMIT 1"), {"t": tid}
        ).first()
        if existing:
            did = existing[0]
        else:
            did = str(uuid.uuid4())
            bind.execute(
                sa.text(
                    "INSERT INTO departments (id, tenant_id, slug, name, color, label, is_default, active, sort_order,"
                    " settings, created_at, updated_at) VALUES (:id, :t, 'general', 'General', '#3D5AFE', 'GENERAL',"
                    " :yes, :yes, 0, '{}', :now, :now)"
                ),
                {"id": did, "t": tid, "now": now, "yes": True},
            )
        for table in STRICT_TABLES + ROUTED_TABLES:
            if _has_table(table):
                bind.execute(
                    sa.text(f"UPDATE {table} SET department_id = :d WHERE tenant_id = :t AND department_id IS NULL"),
                    {"d": did, "t": tid},
                )
        bind.execute(
            sa.text("UPDATE tenant_memberships SET department_id = :d WHERE tenant_id = :t AND department_id IS NULL"),
            {"d": did, "t": tid},
        )
    bind.execute(sa.text("UPDATE tenant_memberships SET level = 'company_admin' WHERE is_owner = :yes"), {"yes": True})

    # ── unicidad por departamento
    for table, col, old, new in PER_DEPT_UNIQUE:
        if not _has_table(table):
            continue
        names = {u.get("name") for u in _insp().get_unique_constraints(table)}
        if old in names:
            op.drop_constraint(old, table, type_="unique")
        if new in names:
            continue
        if pg:
            bind.execute(sa.text(
                f"ALTER TABLE {table} ADD CONSTRAINT {new} UNIQUE NULLS NOT DISTINCT (tenant_id, department_id, {col})"
            ))
        else:
            op.create_unique_constraint(new, table, ["tenant_id", "department_id", col])

    # ── paquetes y catálogo MCP de la plataforma
    if not _has_table("package_releases"):
        op.create_table(
            "package_releases",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("package_id", sa.String(80), nullable=False, index=True),
            sa.Column("version", sa.String(40), nullable=False),
            sa.Column("name", sa.Unicode(200), nullable=False),
            sa.Column("kind", sa.String(20), nullable=False, server_default="company"),
            sa.Column("vendor", sa.Unicode(120), nullable=True),
            sa.Column("description", sa.UnicodeText(), nullable=True),
            sa.Column("sha256", sa.String(64), nullable=False),
            sa.Column("signed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("storage_path", sa.String(400), nullable=False),
            sa.Column("manifest", PortableJSON(), nullable=False, server_default="{}"),
            sa.Column("price_cents", sa.Integer(), nullable=True),
            sa.Column("uploaded_by_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("package_id", "version", name="uq_package_release_version"),
        )
    if not _has_table("package_licenses"):
        op.create_table(
            "package_licenses",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("package_id", sa.String(80), nullable=False, index=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="activa"),
            sa.Column("source", sa.String(20), nullable=False, server_default="superadmin"),
            sa.Column("valid_until", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("tenant_id", "package_id", name="uq_package_license"),
        )
    if not _has_table("package_installs"):
        op.create_table(
            "package_installs",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("release_id", GUID(), sa.ForeignKey("package_releases.id", ondelete="SET NULL"), nullable=True),
            sa.Column("package_id", sa.String(80), nullable=False, index=True),
            sa.Column("version", sa.String(40), nullable=False),
            sa.Column("previous_version", sa.String(40), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="aplicado"),
            sa.Column("fingerprints", PortableJSON(), nullable=False, server_default="{}"),
            sa.Column("journal", PortableJSON(), nullable=False, server_default="[]"),
            sa.Column("files_journal", PortableJSON(), nullable=False, server_default="[]"),
            sa.Column("summary", PortableJSON(), nullable=False, server_default="{}"),
            sa.Column("options", PortableJSON(), nullable=False, server_default="{}"),
            sa.Column("installed_by_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("reverted_at", sa.DateTime(), nullable=True),
        )
    if not _has_table("mcp_catalog"):
        op.create_table(
            "mcp_catalog",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("slug", sa.String(80), nullable=False, unique=True, index=True),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("domain", sa.String(200), nullable=True),
            sa.Column("host", sa.String(200), nullable=True),
            sa.Column("port", sa.Integer(), nullable=True),
            sa.Column("path", sa.String(200), nullable=True),
            sa.Column("tls", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("simulated", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("credential_provider", sa.String(40), nullable=True),
            sa.Column("tools", PortableJSON(), nullable=False, server_default="[]"),
            sa.Column("description", sa.UnicodeText(), nullable=True),
            sa.Column("source_package", sa.String(80), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )

    # ── Postgres: RLS
    if pg:
        bind.execute(sa.text(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {APP_ROLE}"))
        tenant_cond = (
            "(current_setting('app.bypass_rls', true) = 'on' "
            "OR tenant_id::text = current_setting('app.tenant_id', true))"
        )
        bind.execute(sa.text("ALTER TABLE departments ENABLE ROW LEVEL SECURITY"))
        bind.execute(sa.text("ALTER TABLE departments FORCE ROW LEVEL SECURITY"))
        bind.execute(sa.text(f"DROP POLICY IF EXISTS {TENANT_POLICY} ON departments"))
        bind.execute(sa.text(
            f"CREATE POLICY {TENANT_POLICY} ON departments USING {tenant_cond} WITH CHECK {tenant_cond}"))

        base = (
            "current_setting('app.bypass_rls', true) = 'on' "
            "OR coalesce(current_setting('app.department_id', true), '') = '' "
            "OR department_id::text = current_setting('app.department_id', true)"
        )
        conds = {t: f"({base})" for t in STRICT_TABLES}
        conds.update({t: f"({base} OR department_id IS NULL)" for t in SHARED_TABLES})
        conds.update({
            t: f"({base} OR target_department_id::text = current_setting('app.department_id', true))"
            for t in ROUTED_TABLES
        })
        for table, cond in conds.items():
            if not _has_table(table):
                continue
            bind.execute(sa.text(f"DROP POLICY IF EXISTS {DEPT_POLICY} ON {table}"))
            bind.execute(sa.text(
                f"CREATE POLICY {DEPT_POLICY} ON {table} AS RESTRICTIVE USING {cond} WITH CHECK {cond}"))


def downgrade() -> None:
    raise NotImplementedError("CWP 5.0 (departamentos) no se revierte: restaura una copia de seguridad.")
