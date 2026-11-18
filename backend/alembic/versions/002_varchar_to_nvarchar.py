"""VARCHAR → NVARCHAR en columnas de texto visible (Unicode / acentos / iconos)."""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = "002_varchar_to_nvarchar"
down_revision: Union[str, Sequence[str], None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Identificadores (slug, email, status) se dejan en VARCHAR: tienen índices únicos.
_COLUMNS: tuple[tuple[str, str], ...] = (
    ("agents", "icon"),
    ("agents", "name"),
    ("agents", "owner"),
    ("agents", "mission"),
    ("audit_events", "actor_label"),
    ("audit_events", "action"),
    ("audit_events", "detail"),
    ("conversation_messages", "content_html"),
    ("inbox_items", "icon"),
    ("inbox_items", "title"),
    ("inbox_items", "description"),
    ("inbox_items", "when_label"),
    ("knowledge_docs", "name"),
    ("knowledge_docs", "summary"),
    ("knowledge_docs", "excerpt"),
    ("knowledge_docs", "updated_by"),
    ("mcp_servers", "name"),
    ("mcp_tools", "name"),
    ("mcp_tools", "description"),
    ("permissions", "description"),
    ("roles", "description"),
    ("skills", "name"),
    ("skills", "summary"),
    ("skills", "description"),
    ("users", "first_name"),
    ("users", "last_name"),
    ("users", "bio"),
    ("users", "avatar_url"),
    ("users", "disabled_reason"),
)


def upgrade() -> None:
    conn = op.get_bind()
    # Solo SQL Server distingue VARCHAR/NVARCHAR; en el resto de motores VARCHAR ya es Unicode.
    if conn.dialect.name != "mssql":
        return
    existing = {
        (row[0], row[1]): (row[2], row[3])
        for row in conn.execute(
            text(
                """
                SELECT TABLE_NAME, COLUMN_NAME, CHARACTER_MAXIMUM_LENGTH, IS_NULLABLE
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = 'dbo' AND DATA_TYPE = 'varchar'
                """
            )
        ).fetchall()
    }
    for table, column in _COLUMNS:
        meta = existing.get((table, column))
        if not meta:
            continue
        length, nullable = meta
        ntype = "NVARCHAR(max)" if length is None or int(length) < 0 else f"NVARCHAR({int(length)})"
        null_sql = "NULL" if nullable == "YES" else "NOT NULL"
        conn.execute(
            text(f"ALTER TABLE dbo.[{table}] ALTER COLUMN [{column}] {ntype} {null_sql}")
        )


def downgrade() -> None:
    pass
