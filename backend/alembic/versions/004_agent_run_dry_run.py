"""Modo prueba de ciclos (B6): bandera dry_run en agent_runs."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "004_agent_run_dry_run"
down_revision: Union[str, None] = "003_agent_runs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "agent_runs",
        # sa.false() compila al literal correcto en cada dialecto (0 en mssql, false en postgres).
        sa.Column("dry_run", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("agent_runs", "dry_run")
