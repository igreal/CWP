"""Áreas anidadas de capacidades y area_id en skills."""
from typing import Sequence, Union
from datetime import datetime

from alembic import op
import sqlalchemy as sa

from app.core.db_types import GUID

revision: str = "011_skill_areas"
down_revision: Union[str, None] = "010_conversation_files"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UNCLASSIFIED_ID = "00000000-0000-4000-8000-000000000011"


def upgrade() -> None:
    op.create_table(
        "skill_areas",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.Unicode(length=200), nullable=False),
        sa.Column("path", sa.String(length=400), nullable=False),
        sa.Column("description", sa.UnicodeText(), nullable=True),
        sa.Column("parent_id", GUID(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["parent_id"], ["skill_areas.id"]),
        sa.UniqueConstraint("path", name="uq_skill_areas_path"),
    )
    op.create_index("ix_skill_areas_path", "skill_areas", ["path"])
    op.create_index("ix_skill_areas_parent_id", "skill_areas", ["parent_id"])

    op.add_column("skills", sa.Column("area_id", GUID(), nullable=True))
    op.create_foreign_key(
        "fk_skills_area_id",
        "skills",
        "skill_areas",
        ["area_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_skills_area_id", "skills", ["area_id"])

    bind = op.get_bind()
    now = datetime.utcnow()
    unclassified_id = UNCLASSIFIED_ID
    bind.execute(
        sa.text(
            "INSERT INTO skill_areas (id, slug, name, path, description, parent_id, sort_order, created_at, updated_at) "
            "VALUES (:id, :slug, :name, :path, :description, NULL, 0, :created_at, :updated_at)"
        ),
        {
            "id": unclassified_id,
            "slug": "sin-clasificar",
            "name": "Sin clasificar",
            "path": "sin-clasificar/",
            "description": "Capacidades existentes que aún no tienen tipología.",
            "created_at": now,
            "updated_at": now,
        },
    )
    bind.execute(
        sa.text("UPDATE skills SET area_id = :area_id WHERE area_id IS NULL"),
        {"area_id": unclassified_id},
    )


def downgrade() -> None:
    op.drop_index("ix_skills_area_id", table_name="skills")
    op.drop_constraint("fk_skills_area_id", "skills", type_="foreignkey")
    op.drop_column("skills", "area_id")
    op.drop_index("ix_skill_areas_parent_id", table_name="skill_areas")
    op.drop_index("ix_skill_areas_path", table_name="skill_areas")
    op.drop_table("skill_areas")
