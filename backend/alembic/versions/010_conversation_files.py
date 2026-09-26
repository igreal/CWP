"""Ficheros adjuntos a conversaciones de inbox."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.db_types import GUID

revision: str = "010_conversation_files"
down_revision: Union[str, None] = "009_knowledge_areas"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "conversation_files",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("session_id", GUID(), nullable=False),
        sa.Column("filename", sa.Unicode(length=300), nullable=False),
        sa.Column("content_type", sa.String(length=150), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("origin", sa.String(length=10), nullable=False),
        sa.Column("uploaded_by", GUID(), nullable=True),
        sa.Column("storage_ref", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["conversation_sessions.id"]),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_conversation_files_session_id", "conversation_files", ["session_id"])


def downgrade() -> None:
    op.drop_index("ix_conversation_files_session_id", table_name="conversation_files")
    op.drop_table("conversation_files")
