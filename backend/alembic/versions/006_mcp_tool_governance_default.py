"""Default de mcp_tools.governance vacío: una tool nueva nace sin clasificar.

Las filas existentes con «read» se mantienen: ya están clasificadas.
Solo cambia el server_default para que una ruta futura no herede el benigno.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "006_mcp_tool_governance_default"
down_revision: Union[str, None] = "005_run_files"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "mcp_tools",
        "governance",
        existing_type=sa.String(length=32),
        existing_nullable=False,
        server_default="",
    )


def downgrade() -> None:
    op.alter_column(
        "mcp_tools",
        "governance",
        existing_type=sa.String(length=32),
        existing_nullable=False,
        server_default="read",
    )
