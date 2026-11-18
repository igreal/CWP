"""Responsable vinculado a users (agentes y capacidades)."""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.db_types import GUID

revision: str = "013_owner_user_id"
down_revision: Union[str, None] = "012_skill_done_when"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "agents",
        sa.Column("owner_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_agents_owner_user_id", "agents", ["owner_user_id"])
    op.add_column(
        "skills",
        sa.Column("owner_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_skills_owner_user_id", "skills", ["owner_user_id"])


def downgrade() -> None:
    op.drop_index("ix_skills_owner_user_id", table_name="skills")
    op.drop_column("skills", "owner_user_id")
    op.drop_index("ix_agents_owner_user_id", table_name="agents")
    op.drop_column("agents", "owner_user_id")
