"""Ajustes de motor editables desde Ajustes (overlay sobre .env)."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.db_types import GUID, PortableJSON

revision: str = "018_platform_runtime_settings"
down_revision: Union[str, None] = "017_run_file_source_path"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if sa.inspect(bind).has_table("platform_runtime_settings"):
        return
    op.create_table(
        "platform_runtime_settings",
        sa.Column("id", sa.String(length=16), nullable=False),
        sa.Column("values", PortableJSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("updated_by", GUID(), nullable=True),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("platform_runtime_settings")
