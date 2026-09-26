"""Deployment de Azure OpenAI por agente (override del de plataforma)."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "019_agent_llm_deployment"
down_revision: Union[str, None] = "018_platform_runtime_settings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("llm_deployment", sa.String(length=120), nullable=True))


def downgrade() -> None:
    op.drop_column("agents", "llm_deployment")
