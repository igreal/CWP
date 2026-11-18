"""done_when en skills: cierre de fase declarado, no inferido por Excel."""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.db_types import PortableJSON

revision: str = "012_skill_done_when"
down_revision: Union[str, None] = "011_skill_areas"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "skills",
        sa.Column("done_when", PortableJSON(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("skills", "done_when")
