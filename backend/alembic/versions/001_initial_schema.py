"""Esquema inicial Kiril — SQL Server / Azure SQL.

Sustituye el historial incremental 001–011. Bases ya migradas al head anterior
deben recrearse o ejecutar: alembic stamp 001_initial_schema
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.db_types import GUID, PortableJSON

revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_roles_name", "roles", ["name"], unique=True)

    op.create_table(
        "permissions",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_permissions_name", "permissions", ["name"], unique=True)

    op.create_table(
        "role_permissions",
        sa.Column("role_id", GUID(), nullable=False),
        sa.Column("permission_id", GUID(), nullable=False),
        sa.ForeignKeyConstraint(["permission_id"], ["permissions.id"]),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
        sa.PrimaryKeyConstraint("role_id", "permission_id"),
    )

    op.create_table(
        "users",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("first_name", sa.String(length=120), nullable=True),
        sa.Column("last_name", sa.String(length=120), nullable=True),
        sa.Column("role_id", GUID(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("phone_number", sa.String(length=50), nullable=True),
        sa.Column("push_token", sa.Text(), nullable=True),
        sa.Column("locale", sa.String(length=10), nullable=True, server_default="es"),
        sa.Column("avatar_url", sa.Text(), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("background_image", sa.String(length=50), nullable=True, server_default="1"),
        sa.Column("password_reset_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(), nullable=True),
        sa.Column("disabled_at", sa.DateTime(), nullable=True),
        sa.Column("disabled_reason", sa.Text(), nullable=True),
        sa.Column("disabled_by", GUID(), nullable=True),
        sa.Column("is_superadmin", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["disabled_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "agents",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("icon", sa.String(length=16), nullable=True),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("owner", sa.String(length=200), nullable=True),
        sa.Column("alcance", PortableJSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("mission", sa.Text(), nullable=True),
        sa.Column("reglas", PortableJSON(), nullable=False),
        sa.Column("response_config", PortableJSON(), nullable=False, server_default="{}"),
        sa.Column("trigger_config", PortableJSON(), nullable=True),
        sa.Column("checkpoint_config", PortableJSON(), nullable=True),
        sa.Column("routing_users", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agents_slug", "agents", ["slug"], unique=True)

    op.create_table(
        "mcp_servers",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("domain", sa.String(length=200), nullable=True),
        sa.Column("accent", sa.String(length=32), nullable=True),
        sa.Column("host", sa.String(length=200), nullable=True),
        sa.Column("port", sa.Integer(), nullable=True),
        sa.Column("path", sa.String(length=200), nullable=True),
        sa.Column("tls", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("last_sync", sa.String(length=120), nullable=True),
        sa.Column("simulated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mcp_servers_slug", "mcp_servers", ["slug"], unique=True)

    op.create_table(
        "skills",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("version", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("owner", sa.String(length=200), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("flujo", PortableJSON(), nullable=False),
        sa.Column("reglas", PortableJSON(), nullable=False),
        sa.Column("required_tools", PortableJSON(), nullable=False),
        sa.Column("guardrails", PortableJSON(), nullable=False),
        sa.Column("history", PortableJSON(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_skills_slug", "skills", ["slug"], unique=True)

    op.create_table(
        "knowledge_docs",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("version", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("updated_label", sa.String(length=32), nullable=True),
        sa.Column("updated_by", sa.String(length=200), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("when_use", PortableJSON(), nullable=False),
        sa.Column("not_for", PortableJSON(), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=True),
        sa.Column("editable", sa.String(length=32), nullable=True),
        sa.Column("history", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_knowledge_docs_slug", "knowledge_docs", ["slug"], unique=True)

    op.create_table(
        "mcp_tools",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("server_id", GUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("input_schema", PortableJSON(), nullable=True),
        sa.Column("governance", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["server_id"], ["mcp_servers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mcp_tools_server_id", "mcp_tools", ["server_id"])

    op.create_table(
        "agent_skills",
        sa.Column("agent_id", GUID(), nullable=False),
        sa.Column("skill_id", GUID(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"]),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"]),
        sa.PrimaryKeyConstraint("agent_id", "skill_id"),
    )
    op.create_table(
        "agent_knowledge",
        sa.Column("agent_id", GUID(), nullable=False),
        sa.Column("knowledge_id", GUID(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"]),
        sa.ForeignKeyConstraint(["knowledge_id"], ["knowledge_docs.id"]),
        sa.PrimaryKeyConstraint("agent_id", "knowledge_id"),
    )
    op.create_table(
        "skill_knowledge",
        sa.Column("skill_id", GUID(), nullable=False),
        sa.Column("knowledge_id", GUID(), nullable=False),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"]),
        sa.ForeignKeyConstraint(["knowledge_id"], ["knowledge_docs.id"]),
        sa.PrimaryKeyConstraint("skill_id", "knowledge_id"),
    )
    op.create_table(
        "agent_mcp_grants",
        sa.Column("agent_id", GUID(), nullable=False),
        sa.Column("mcp_server_id", GUID(), nullable=False),
        sa.Column("access_level", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"]),
        sa.ForeignKeyConstraint(["mcp_server_id"], ["mcp_servers.id"]),
        sa.PrimaryKeyConstraint("agent_id", "mcp_server_id"),
    )

    op.create_table(
        "conversation_sessions",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("correlation_id", sa.String(length=80), nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("agent_id", GUID(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("asset_ctx", sa.String(length=200), nullable=True),
        sa.Column("search_ctx", PortableJSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_conversation_sessions_correlation_id",
        "conversation_sessions",
        ["correlation_id"],
        unique=True,
    )
    op.create_index("ix_conversation_sessions_user_id", "conversation_sessions", ["user_id"])

    op.create_table(
        "conversation_messages",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("session_id", GUID(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content_html", sa.Text(), nullable=False),
        sa.Column("content_blocks", PortableJSON(), nullable=False, server_default="[]"),
        sa.Column("trace", PortableJSON(), nullable=True),
        sa.Column("out_scope", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["conversation_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_conversation_messages_session_id", "conversation_messages", ["session_id"])

    op.create_table(
        "audit_events",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("correlation_id", sa.String(length=80), nullable=False),
        sa.Column("actor_type", sa.String(length=16), nullable=False),
        sa.Column("actor_label", sa.String(length=120), nullable=False),
        sa.Column("action", sa.String(length=200), nullable=False),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("result", sa.String(length=32), nullable=False),
        sa.Column("session_id", GUID(), nullable=True),
        sa.Column("user_id", GUID(), nullable=True),
        sa.Column("agent_id", GUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"]),
        sa.ForeignKeyConstraint(["session_id"], ["conversation_sessions.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_events_correlation_id", "audit_events", ["correlation_id"])
    op.create_index("ix_audit_events_created_at", "audit_events", ["created_at"])

    op.create_table(
        "inbox_items",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("item_type", sa.String(length=32), nullable=False),
        sa.Column("agent_id", GUID(), nullable=True),
        sa.Column("icon", sa.String(length=16), nullable=True),
        sa.Column("icon_class", sa.String(length=32), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("when_label", sa.String(length=80), nullable=True),
        sa.Column("correlation_id", sa.String(length=80), nullable=False),
        sa.Column("routing_users", PortableJSON(), nullable=False),
        sa.Column("process_status", sa.String(length=32), nullable=True),
        sa.Column("resolved", sa.Boolean(), nullable=False),
        sa.Column("scope", PortableJSON(), nullable=True),
        sa.Column("session_id", GUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"]),
        sa.ForeignKeyConstraint(["session_id"], ["conversation_sessions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inbox_items_slug", "inbox_items", ["slug"], unique=True)
    op.create_index("ix_inbox_items_correlation_id", "inbox_items", ["correlation_id"])

    op.create_table(
        "role_mcp_grants",
        sa.Column("role_id", GUID(), nullable=False),
        sa.Column("mcp_server_id", GUID(), nullable=False),
        sa.Column("access_level", sa.String(length=16), nullable=False, server_default="none"),
        sa.ForeignKeyConstraint(["mcp_server_id"], ["mcp_servers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("role_id", "mcp_server_id"),
    )
    op.create_table(
        "role_mcp_tool_grants",
        sa.Column("role_id", GUID(), nullable=False),
        sa.Column("mcp_tool_id", GUID(), nullable=False),
        sa.ForeignKeyConstraint(["mcp_tool_id"], ["mcp_tools.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("role_id", "mcp_tool_id"),
    )
    op.create_table(
        "agent_mcp_tool_grants",
        sa.Column("agent_id", GUID(), nullable=False),
        sa.Column("mcp_tool_id", GUID(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["mcp_tool_id"], ["mcp_tools.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("agent_id", "mcp_tool_id"),
    )
    op.create_table(
        "agent_access",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("agent_id", GUID(), nullable=False),
        sa.Column("principal_type", sa.String(length=16), nullable=False),
        sa.Column("principal_id", GUID(), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("agent_id", "principal_type", "principal_id", name="uq_agent_access_principal"),
    )
    op.create_index("ix_agent_access_agent_id", "agent_access", ["agent_id"])
    op.create_index("ix_agent_access_principal_id", "agent_access", ["principal_id"])


def downgrade() -> None:
    op.drop_index("ix_agent_access_principal_id", table_name="agent_access")
    op.drop_index("ix_agent_access_agent_id", table_name="agent_access")
    op.drop_table("agent_access")
    op.drop_table("agent_mcp_tool_grants")
    op.drop_table("role_mcp_tool_grants")
    op.drop_table("role_mcp_grants")
    op.drop_index("ix_inbox_items_correlation_id", table_name="inbox_items")
    op.drop_index("ix_inbox_items_slug", table_name="inbox_items")
    op.drop_table("inbox_items")
    op.drop_index("ix_audit_events_created_at", table_name="audit_events")
    op.drop_index("ix_audit_events_correlation_id", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_index("ix_conversation_messages_session_id", table_name="conversation_messages")
    op.drop_table("conversation_messages")
    op.drop_index("ix_conversation_sessions_user_id", table_name="conversation_sessions")
    op.drop_index("ix_conversation_sessions_correlation_id", table_name="conversation_sessions")
    op.drop_table("conversation_sessions")
    op.drop_table("agent_mcp_grants")
    op.drop_table("skill_knowledge")
    op.drop_table("agent_knowledge")
    op.drop_table("agent_skills")
    op.drop_index("ix_mcp_tools_server_id", table_name="mcp_tools")
    op.drop_table("mcp_tools")
    op.drop_index("ix_knowledge_docs_slug", table_name="knowledge_docs")
    op.drop_table("knowledge_docs")
    op.drop_index("ix_skills_slug", table_name="skills")
    op.drop_table("skills")
    op.drop_index("ix_mcp_servers_slug", table_name="mcp_servers")
    op.drop_table("mcp_servers")
    op.drop_index("ix_agents_slug", table_name="agents")
    op.drop_table("agents")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    op.drop_table("role_permissions")
    op.drop_index("ix_permissions_name", table_name="permissions")
    op.drop_table("permissions")
    op.drop_index("ix_roles_name", table_name="roles")
    op.drop_table("roles")
