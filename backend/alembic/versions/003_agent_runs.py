"""Motor de ejecución de ciclos (K1/K4/K6): agent_runs, pasos, aprobaciones y run_id en inbox."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.db_types import GUID, PortableJSON

revision: str = "003_agent_runs"
down_revision: Union[str, None] = "002_varchar_to_nvarchar"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_runs",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("agent_id", GUID(), nullable=False),
        sa.Column("correlation_id", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("context", PortableJSON(), nullable=False),
        sa.Column("waiting_on", PortableJSON(), nullable=True),
        sa.Column("wake_at", sa.DateTime(), nullable=True),
        sa.Column("turns_used", sa.Integer(), nullable=False),
        sa.Column("max_turns", sa.Integer(), nullable=False),
        sa.Column("lock_owner", sa.String(length=80), nullable=True),
        sa.Column("lock_expires_at", sa.DateTime(), nullable=True),
        sa.Column("row_version", sa.Integer(), nullable=False),
        sa.Column("summary", sa.UnicodeText(), nullable=True),
        sa.Column("result", PortableJSON(), nullable=True),
        sa.Column("last_error", sa.UnicodeText(), nullable=True),
        sa.Column("created_by", GUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_runs_agent_id", "agent_runs", ["agent_id"])
    op.create_index("ix_agent_runs_correlation_id", "agent_runs", ["correlation_id"])
    op.create_index("ix_agent_runs_status", "agent_runs", ["status"])
    op.create_index("ix_agent_runs_wake_at", "agent_runs", ["wake_at"])

    op.create_table(
        "agent_run_steps",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("run_id", GUID(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("title", sa.Unicode(length=300), nullable=True),
        sa.Column("detail", PortableJSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["agent_runs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_run_steps_run_id", "agent_run_steps", ["run_id"])
    op.create_index("ix_agent_run_steps_run_seq", "agent_run_steps", ["run_id", "seq"])

    op.create_table(
        "agent_run_approvals",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("run_id", GUID(), nullable=False),
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("title", sa.Unicode(length=300), nullable=False),
        sa.Column("context_html", sa.UnicodeText(), nullable=True),
        sa.Column("requested_to", PortableJSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("verdict", sa.String(length=16), nullable=True),
        sa.Column("payload", PortableJSON(), nullable=True),
        sa.Column("decided_by", GUID(), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["agent_runs.id"]),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_run_approvals_run_id", "agent_run_approvals", ["run_id"])
    op.create_index("ix_agent_run_approvals_status", "agent_run_approvals", ["status"])

    op.add_column("inbox_items", sa.Column("run_id", GUID(), nullable=True))
    op.create_foreign_key(
        "fk_inbox_items_run_id", "inbox_items", "agent_runs", ["run_id"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint("fk_inbox_items_run_id", "inbox_items", type_="foreignkey")
    op.drop_column("inbox_items", "run_id")
    op.drop_index("ix_agent_run_approvals_status", table_name="agent_run_approvals")
    op.drop_index("ix_agent_run_approvals_run_id", table_name="agent_run_approvals")
    op.drop_table("agent_run_approvals")
    op.drop_index("ix_agent_run_steps_run_seq", table_name="agent_run_steps")
    op.drop_index("ix_agent_run_steps_run_id", table_name="agent_run_steps")
    op.drop_table("agent_run_steps")
    op.drop_index("ix_agent_runs_wake_at", table_name="agent_runs")
    op.drop_index("ix_agent_runs_status", table_name="agent_runs")
    op.drop_index("ix_agent_runs_correlation_id", table_name="agent_runs")
    op.drop_index("ix_agent_runs_agent_id", table_name="agent_runs")
    op.drop_table("agent_runs")


