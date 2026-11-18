"""Multiempresa: empresas, membresías, planes, proveedores LLM, integraciones, cobros,
tenant_id en todas las tablas de negocio, unicidad por empresa y RLS en Postgres.

Los datos existentes pasan a la empresa por defecto (CWP_DEFAULT_TENANT, «principal»).
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "021_multiempresa"
down_revision: Union[str, None] = "020_org_processes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Tablas de negocio que pasan a ser de empresa
TENANT_TABLES = [
    "roles", "role_permissions", "role_mcp_grants", "role_mcp_tool_grants", "role_knowledge_grants",
    "agents", "agent_skills", "agent_knowledge", "agent_mcp_grants", "agent_mcp_tool_grants",
    "agent_access", "agent_knowledge_grants",
    "mcp_servers", "mcp_tools",
    "skills", "skill_areas", "skill_knowledge",
    "knowledge_docs", "knowledge_areas",
    "inbox_items", "conversation_sessions", "conversation_messages", "conversation_files",
    "audit_events", "agent_runs", "agent_run_steps", "agent_run_approvals", "run_files",
    "llm_usage_events",
    "org_units", "org_positions", "org_people", "org_person_agents", "org_processes", "org_process_steps",
    "tenant_integrations",
]

# Unicidad que pasa a ser por empresa: (tabla, columna)
PER_TENANT_UNIQUE = [
    ("agents", "slug"), ("inbox_items", "slug"), ("knowledge_areas", "slug"), ("knowledge_areas", "path_prefix"),
    ("knowledge_docs", "slug"), ("mcp_servers", "slug"), ("org_units", "slug"), ("org_positions", "code"),
    ("org_processes", "code"), ("roles", "name"), ("skills", "slug"), ("skill_areas", "path"),
]

APP_ROLE = "cwp_app"
POLICY = "cwp_tenant_isolation"


def _ts() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    pg = bind.dialect.name.startswith("postgres")

    if not insp.has_table("plans"):
        op.create_table(
            "plans",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("code", sa.String(40), nullable=False),
            sa.Column("name", sa.Unicode(120), nullable=False),
            sa.Column("description", sa.UnicodeText(), nullable=True),
            sa.Column("price_month_cents", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("currency", sa.String(3), nullable=False, server_default="EUR"),
            sa.Column("stripe_price_id", sa.String(120), nullable=True),
            sa.Column("trial_days", sa.Integer(), nullable=False, server_default="14"),
            sa.Column("max_users", sa.Integer(), nullable=True),
            sa.Column("max_agents", sa.Integer(), nullable=True),
            sa.Column("monthly_tokens", sa.Integer(), nullable=True),
            sa.Column("allowed_models", PortableJSON(), nullable=False),
            sa.Column("features", PortableJSON(), nullable=False),
            sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            *_ts(),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_plans_code", "plans", ["code"], unique=True)

    if not insp.has_table("tenants"):
        op.create_table(
            "tenants",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("slug", sa.String(63), nullable=False),
            sa.Column("name", sa.Unicode(200), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="trial"),
            sa.Column("plan_id", GUID(), sa.ForeignKey("plans.id", ondelete="SET NULL"), nullable=True),
            sa.Column("trial_ends_at", sa.DateTime(), nullable=True),
            sa.Column("stripe_customer_id", sa.String(120), nullable=True),
            sa.Column("stripe_subscription_id", sa.String(120), nullable=True),
            sa.Column("subscription_status", sa.String(40), nullable=True),
            sa.Column("current_period_end", sa.DateTime(), nullable=True),
            sa.Column("llm_default", sa.String(160), nullable=True),
            sa.Column("settings", PortableJSON(), nullable=False),
            sa.Column("owner_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            *_ts(),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_tenants_slug", "tenants", ["slug"], unique=True)
        op.create_index("ix_tenants_status", "tenants", ["status"])
        op.create_index("ix_tenants_stripe_customer_id", "tenants", ["stripe_customer_id"])
        op.create_index("ix_tenants_stripe_subscription_id", "tenants", ["stripe_subscription_id"])

    if not insp.has_table("tenant_memberships"):
        op.create_table(
            "tenant_memberships",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", GUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("role_id", GUID(), sa.ForeignKey("roles.id", ondelete="SET NULL"), nullable=True),
            sa.Column("is_owner", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            *_ts(),
            sa.UniqueConstraint("tenant_id", "user_id", name="uq_tenant_membership"),
        )
        op.create_index("ix_tenant_memberships_tenant_id", "tenant_memberships", ["tenant_id"])
        op.create_index("ix_tenant_memberships_user_id", "tenant_memberships", ["user_id"])

    if not insp.has_table("llm_providers"):
        op.create_table(
            "llm_providers",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("slug", sa.String(40), nullable=False),
            sa.Column("name", sa.Unicode(120), nullable=False),
            sa.Column("kind", sa.String(20), nullable=False, server_default="openai"),
            sa.Column("preset", sa.String(40), nullable=True),
            sa.Column("base_url", sa.String(400), nullable=True),
            sa.Column("api_key_enc", sa.UnicodeText(), nullable=True),
            sa.Column("api_version", sa.String(40), nullable=True),
            sa.Column("models", PortableJSON(), nullable=False),
            sa.Column("extra", PortableJSON(), nullable=False),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
            *_ts(),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_llm_providers_slug", "llm_providers", ["slug"], unique=True)

    if not insp.has_table("tenant_integrations"):
        op.create_table(
            "tenant_integrations",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
            sa.Column("provider", sa.String(40), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="conectado"),
            sa.Column("account", sa.Unicode(255), nullable=True),
            sa.Column("data_enc", sa.UnicodeText(), nullable=True),
            sa.Column("meta", PortableJSON(), nullable=False),
            sa.Column("connected_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("tenant_id", "provider", name="uq_tenant_integration"),
        )
        op.create_index("ix_tenant_integrations_tenant_id", "tenant_integrations", ["tenant_id"])

    if not insp.has_table("billing_events"):
        op.create_table(
            "billing_events",
            sa.Column("id", GUID(), primary_key=True),
            sa.Column("stripe_event_id", sa.String(120), nullable=False),
            sa.Column("type", sa.String(80), nullable=False),
            sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="SET NULL"), nullable=True),
            sa.Column("payload", PortableJSON(), nullable=False),
            *_ts(),
        )
        op.create_index("ix_billing_events_stripe_event_id", "billing_events", ["stripe_event_id"], unique=True)
        op.create_index("ix_billing_events_tenant_id", "billing_events", ["tenant_id"])

    # ── empresa por defecto con los datos existentes
    slug = (os.getenv("CWP_DEFAULT_TENANT") or "principal").strip().lower() or "principal"
    name = (os.getenv("CWP_ORG_NAME") or "Cognition Workers").strip()
    row = bind.execute(sa.text("SELECT id FROM tenants WHERE slug = :s"), {"s": slug}).first()
    if row:
        default_id = str(row[0])
    else:
        default_id = str(uuid.uuid4())
        bind.execute(
            sa.text(
                "INSERT INTO tenants (id, slug, name, status, settings, created_at, updated_at) "
                "VALUES (:id, :slug, :name, 'active', :settings, :now, :now)"
            ).bindparams(sa.bindparam("settings", type_=PortableJSON())),
            {"id": default_id, "slug": slug, "name": name, "settings": {"origen": "migración 021", "storage_prefix": ""},
             "now": datetime.utcnow()},
        )

    # ── tenant_id en cada tabla de negocio
    insp = sa.inspect(bind)
    for table in TENANT_TABLES:
        if not insp.has_table(table):
            continue
        cols = {c["name"] for c in insp.get_columns(table)}
        if "tenant_id" in cols:
            continue
        op.add_column(table, sa.Column("tenant_id", GUID(), nullable=True))
        bind.execute(sa.text(f"UPDATE {table} SET tenant_id = :t"), {"t": default_id})
        op.alter_column(table, "tenant_id", nullable=False, existing_type=GUID())
        op.create_foreign_key(f"fk_{table}_tenant_id", table, "tenants", ["tenant_id"], ["id"], ondelete="CASCADE")
        op.create_index(f"ix_{table}_tenant_id", table, ["tenant_id"])

    # ── roles de usuario → membresías en la empresa por defecto
    insp = sa.inspect(bind)
    user_cols = {c["name"] for c in insp.get_columns("users")}
    if "role_id" in user_cols:
        users = bind.execute(sa.text("SELECT id, role_id FROM users WHERE deleted_at IS NULL")).fetchall()
        for uid, rid in users:
            exists = bind.execute(
                sa.text("SELECT 1 FROM tenant_memberships WHERE tenant_id = :t AND user_id = :u"),
                {"t": default_id, "u": str(uid)},
            ).first()
            if not exists:
                bind.execute(
                    sa.text(
                        "INSERT INTO tenant_memberships (id, tenant_id, user_id, role_id, is_owner, is_active, created_at) "
                        "VALUES (:id, :t, :u, :r, :o, :a, :now)"
                    ),
                    {"id": str(uuid.uuid4()), "t": default_id, "u": str(uid), "r": str(rid) if rid else None,
                     "o": False, "a": True, "now": datetime.utcnow()},
                )
        for fk in insp.get_foreign_keys("users"):
            if fk.get("constrained_columns") == ["role_id"] and fk.get("name"):
                op.drop_constraint(fk["name"], "users", type_="foreignkey")
        op.drop_column("users", "role_id")

    # ── unicidad por empresa
    insp = sa.inspect(bind)
    for table, col in PER_TENANT_UNIQUE:
        if not insp.has_table(table):
            continue
        dropped = set()
        for uc in insp.get_unique_constraints(table):
            if uc.get("column_names") == [col] and uc.get("name"):
                op.drop_constraint(uc["name"], table, type_="unique")
                dropped.add(uc["name"])
        for ix in sa.inspect(bind).get_indexes(table):
            if ix["name"] in dropped:
                continue
            if ix.get("unique") and ix.get("column_names") == [col]:
                op.drop_index(ix["name"], table_name=table)
                op.create_index(ix["name"], table, [col])
        name = f"uq_{table}_tenant_{col}"
        existing = {u.get("name") for u in sa.inspect(bind).get_unique_constraints(table)}
        if name not in existing:
            op.create_unique_constraint(name, table, ["tenant_id", col])

    # ── Postgres: rol de aplicación sin bypass + RLS en todas las tablas de empresa
    if pg:
        bind.execute(sa.text(
            f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{APP_ROLE}') "
            f"THEN CREATE ROLE {APP_ROLE} NOLOGIN NOSUPERUSER NOBYPASSRLS; END IF; END $$;"
        ))
        bind.execute(sa.text(f"GRANT USAGE ON SCHEMA public TO {APP_ROLE}"))
        bind.execute(sa.text(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {APP_ROLE}"))
        bind.execute(sa.text(f"GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {APP_ROLE}"))
        bind.execute(sa.text(
            f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {APP_ROLE}"
        ))
        bind.execute(sa.text(
            f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO {APP_ROLE}"
        ))
        # el usuario de conexión puede adoptar el rol (si no es superusuario)
        bind.execute(sa.text(f"GRANT {APP_ROLE} TO CURRENT_USER"))
        cond = (
            "(current_setting('app.bypass_rls', true) = 'on' "
            "OR tenant_id::text = current_setting('app.tenant_id', true))"
        )
        for table in TENANT_TABLES:
            if not sa.inspect(bind).has_table(table):
                continue
            bind.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
            bind.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
            bind.execute(sa.text(f"DROP POLICY IF EXISTS {POLICY} ON {table}"))
            bind.execute(sa.text(f"CREATE POLICY {POLICY} ON {table} USING {cond} WITH CHECK {cond}"))


def downgrade() -> None:
    raise NotImplementedError("La migración a multiempresa no se revierte (restaura una copia de seguridad).")
