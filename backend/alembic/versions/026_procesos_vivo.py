"""CWP 3.2 · Procesos en vivo: seguimiento de instancias por proceso y skills por paso.

Revision ID: 026_procesos_vivo
Revises: 025_mensajeria
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import PortableJSON

revision: str = "026_procesos_vivo"
down_revision: Union[str, None] = "025_mensajeria"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _cols(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    if "tracking" not in _cols("org_processes"):
        op.add_column("org_processes", sa.Column("tracking", PortableJSON(), nullable=True))
    if "skills" not in _cols("org_process_steps"):
        op.add_column("org_process_steps", sa.Column("skills", PortableJSON(), nullable=True))


def downgrade() -> None:
    if "skills" in _cols("org_process_steps"):
        op.drop_column("org_process_steps", "skills")
    if "tracking" in _cols("org_processes"):
        op.drop_column("org_processes", "tracking")
