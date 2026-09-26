"""Renombra el rol de sistema operador_npl → operador."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "007_rename_operador_npl"
down_revision: Union[str, None] = "006_mcp_tool_governance_default"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE roles SET name = 'operador', "
            "description = 'Operador — inbox y consulta al agente' "
            "WHERE name = 'operador_npl'"
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE roles SET name = 'operador_npl', "
            "description = 'Operador NPL — inbox y consulta al agente' "
            "WHERE name = 'operador'"
        )
    )
