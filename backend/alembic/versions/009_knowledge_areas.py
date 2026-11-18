"""Base de conocimiento en Blob: áreas y grants por rol y por agente."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.db_types import GUID

revision: str = "009_knowledge_areas"
down_revision: Union[str, None] = "008_run_pause_close"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "knowledge_areas",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.Unicode(length=200), nullable=False),
        sa.Column("path_prefix", sa.String(length=200), nullable=False),
        sa.Column("description", sa.UnicodeText(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_knowledge_areas_slug"),
        sa.UniqueConstraint("path_prefix", name="uq_knowledge_areas_path_prefix"),
    )
    op.create_index("ix_knowledge_areas_slug", "knowledge_areas", ["slug"])

    op.create_table(
        "role_knowledge_grants",
        sa.Column("role_id", GUID(), nullable=False),
        sa.Column("area_id", GUID(), nullable=False),
        sa.Column("access_level", sa.String(length=16), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["area_id"], ["knowledge_areas.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("role_id", "area_id"),
    )

    op.create_table(
        "agent_knowledge_grants",
        sa.Column("agent_id", GUID(), nullable=False),
        sa.Column("area_id", GUID(), nullable=False),
        sa.Column("access_level", sa.String(length=16), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["area_id"], ["knowledge_areas.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("agent_id", "area_id"),
    )


def downgrade() -> None:
    op.drop_table("agent_knowledge_grants")
    op.drop_table("role_knowledge_grants")
    op.drop_index("ix_knowledge_areas_slug", table_name="knowledge_areas")
    op.drop_table("knowledge_areas")
