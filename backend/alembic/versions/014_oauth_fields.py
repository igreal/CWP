"""Campos OAuth (Microsoft Entra ID) en users."""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "014_oauth_fields"
down_revision: Union[str, None] = "013_owner_user_id"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_INDEX_NAME = "uq_users_oauth_provider_id"


def _inspector():
    return sa.inspect(op.get_bind())


def _column_names(table: str) -> set[str]:
    return {column["name"] for column in _inspector().get_columns(table)}


def _index_names(table: str) -> set[str]:
    return {index["name"] for index in _inspector().get_indexes(table) if index.get("name")}


def _unique_constraint_names(table: str) -> set[str]:
    try:
        return {
            constraint["name"]
            for constraint in _inspector().get_unique_constraints(table)
            if constraint.get("name")
        }
    except NotImplementedError:
        # SQL Server reporta las UNIQUE como índices; ya las cubre _index_names().
        return set()


def upgrade() -> None:
    columns = _column_names("users")
    if "auth_provider" not in columns:
        op.add_column(
            "users",
            sa.Column("auth_provider", sa.String(length=50), nullable=False, server_default="local"),
        )
    if "oauth_provider_id" not in columns:
        op.add_column(
            "users",
            sa.Column("oauth_provider_id", sa.String(length=255), nullable=True),
        )

    # SQL Server trata NULL como valor en UNIQUE: con 2+ usuarios el constraint
    # tumba `alembic upgrade head` y la revisión nueva no llega a ready.
    if _INDEX_NAME in _unique_constraint_names("users"):
        op.drop_constraint(_INDEX_NAME, "users", type_="unique")
    if _INDEX_NAME not in _index_names("users"):
        op.create_index(
            _INDEX_NAME,
            "users",
            ["oauth_provider_id"],
            unique=True,
            mssql_where=sa.text("oauth_provider_id IS NOT NULL"),
            postgresql_where=sa.text("oauth_provider_id IS NOT NULL"),
        )

    op.execute("UPDATE users SET auth_provider = 'local' WHERE auth_provider IS NULL OR auth_provider = ''")
    op.alter_column("users", "auth_provider", server_default=None)


def downgrade() -> None:
    if _INDEX_NAME in _index_names("users"):
        op.drop_index(_INDEX_NAME, table_name="users")
    elif _INDEX_NAME in _unique_constraint_names("users"):
        op.drop_constraint(_INDEX_NAME, "users", type_="unique")
    columns = _column_names("users")
    if "oauth_provider_id" in columns:
        op.drop_column("users", "oauth_provider_id")
    if "auth_provider" in columns:
        op.drop_column("users", "auth_provider")
