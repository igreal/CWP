"""CWP 6.0 · preferencias de menú por usuario y suscripciones de IA por empresa.

- ``user_preferences``: orden/favoritos/colapsado del menú lateral, por usuario.
- ``tenant_llm_subscriptions``: suscripciones de IA contratadas por la empresa
  (proveedor, clave cifrada, modelos permitidos, prioridad y tope mensual).

Revision ID: 029_ui_branding_ia
Revises: 028_marca_cwp
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "029_ui_branding_ia"
down_revision: Union[str, None] = "028_marca_cwp"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_preferences",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("user_id", GUID(),
                  sa.ForeignKey("users.id", ondelete="CASCADE"),
                  nullable=False, unique=True),
        sa.Column("nav_order", PortableJSON(), nullable=False, server_default="[]"),
        sa.Column("nav_favorites", PortableJSON(), nullable=False, server_default="[]"),
        sa.Column("sidebar_collapsed", PortableJSON(), nullable=True),
        sa.Column("extra", PortableJSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_user_preferences_user_id", "user_preferences", ["user_id"])

    op.create_table(
        "tenant_llm_subscriptions",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("name", sa.Unicode(120), nullable=False),
        sa.Column("api_key_enc", sa.UnicodeText(), nullable=True),
        sa.Column("base_url", sa.String(300), nullable=True),
        sa.Column("models", PortableJSON(), nullable=False, server_default="[]"),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("monthly_budget_cents", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("tenant_id", GUID(), nullable=False),
        sa.Column("department_id", GUID(), nullable=True),
        sa.UniqueConstraint("tenant_id", "provider", name="uq_tenant_llm_sub_provider"),
    )


def downgrade() -> None:
    op.drop_table("tenant_llm_subscriptions")
    op.drop_table("user_preferences")
