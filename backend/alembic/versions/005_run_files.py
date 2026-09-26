"""Ficheros de ciclos (B1): tabla run_files y adjuntos en aprobaciones."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.db_types import GUID, PortableJSON

revision: str = "005_run_files"
down_revision: Union[str, None] = "004_agent_run_dry_run"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "run_files",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("run_id", GUID(), nullable=False),
        sa.Column("context_key", sa.String(length=80), nullable=True),
        sa.Column("filename", sa.Unicode(length=300), nullable=False),
        sa.Column("content_type", sa.String(length=150), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("origin", sa.String(length=10), nullable=False),
        sa.Column("step_seq", sa.Integer(), nullable=True),
        sa.Column("uploaded_by", GUID(), nullable=True),
        sa.Column("storage_ref", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("purged_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["run_id"], ["agent_runs.id"]),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_run_files_run_id", "run_files", ["run_id"])

    op.add_column("agent_run_approvals", sa.Column("attachments", PortableJSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("agent_run_approvals", "attachments")
    op.drop_index("ix_run_files_run_id", table_name="run_files")
    op.drop_table("run_files")
