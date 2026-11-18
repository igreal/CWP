"""Ciclo conversacional: bandera stop_requested para detener un run en marcha.

Los estados nuevos (paused, pending_close) no requieren cambio de esquema:
status ya es un String(32).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "008_run_pause_close"
down_revision: Union[str, None] = "007_rename_operador_npl"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "agent_runs",
        sa.Column("stop_requested", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("agent_runs", "stop_requested")
