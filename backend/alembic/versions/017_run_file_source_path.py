"""Ruta de origen en run_files (ficheros traídos del conocimiento)."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "017_run_file_source_path"
down_revision: Union[str, None] = "016_fix_gpt54mini_price"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "run_files",
        sa.Column("source_path", sa.Unicode(length=500), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("run_files", "source_path")
