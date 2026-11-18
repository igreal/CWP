"""Organigrama híbrido y mapa de procesos."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.db_types import GUID, PortableJSON

revision: str = "020_org_processes"
down_revision: Union[str, None] = "019_agent_llm_deployment"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ts() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    if sa.inspect(bind).has_table("org_units"):
        return

    op.create_table(
        "org_units",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("name", sa.Unicode(200), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("parent_id", GUID(), sa.ForeignKey("org_units.id", ondelete="SET NULL"), nullable=True),
        sa.Column("description", sa.UnicodeText(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        *_ts(),
    )
    op.create_index("ix_org_units_slug", "org_units", ["slug"], unique=True)
    op.create_index("ix_org_units_parent_id", "org_units", ["parent_id"])

    op.create_table(
        "org_positions",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("title", sa.Unicode(200), nullable=False),
        sa.Column("unit_id", GUID(), sa.ForeignKey("org_units.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reports_to_id", GUID(), sa.ForeignKey("org_positions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("mission", sa.UnicodeText(), nullable=True),
        sa.Column("description", sa.UnicodeText(), nullable=True),
        sa.Column("responsibilities", PortableJSON(), nullable=False),
        sa.Column("competencies", PortableJSON(), nullable=False),
        sa.Column("kpis", PortableJSON(), nullable=False),
        sa.Column("systems", PortableJSON(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        *_ts(),
    )
    op.create_index("ix_org_positions_code", "org_positions", ["code"], unique=True)
    op.create_index("ix_org_positions_unit_id", "org_positions", ["unit_id"])
    op.create_index("ix_org_positions_reports_to_id", "org_positions", ["reports_to_id"])

    op.create_table(
        "org_people",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("full_name", sa.Unicode(200), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("position_id", GUID(), sa.ForeignKey("org_positions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("location", sa.Unicode(120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        *_ts(),
    )
    op.create_index("ix_org_people_position_id", "org_people", ["position_id"])
    op.create_index("ix_org_people_user_id", "org_people", ["user_id"])

    op.create_table(
        "org_person_agents",
        sa.Column("person_id", GUID(), sa.ForeignKey("org_people.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("relation", sa.String(32), nullable=False, server_default="responsable"),
    )

    op.create_table(
        "org_processes",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.Unicode(200), nullable=False),
        sa.Column("unit_id", GUID(), sa.ForeignKey("org_units.id", ondelete="SET NULL"), nullable=True),
        sa.Column("owner_position_id", GUID(), sa.ForeignKey("org_positions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("trigger", sa.UnicodeText(), nullable=True),
        sa.Column("description", sa.UnicodeText(), nullable=True),
        sa.Column("frequency", sa.Unicode(80), nullable=True),
        sa.Column("volume_month", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="activo"),
        sa.Column("lanes", PortableJSON(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        *_ts(),
    )
    op.create_index("ix_org_processes_code", "org_processes", ["code"], unique=True)
    op.create_index("ix_org_processes_unit_id", "org_processes", ["unit_id"])

    op.create_table(
        "org_process_steps",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("process_id", GUID(), sa.ForeignKey("org_processes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("key", sa.String(40), nullable=False),
        sa.Column("name", sa.Unicode(200), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False, server_default="tarea"),
        sa.Column("lane_key", sa.String(40), nullable=True),
        sa.Column("description", sa.UnicodeText(), nullable=True),
        sa.Column("dara", sa.String(32), nullable=True),
        sa.Column("current_level", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("target_level", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("agent_id", GUID(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("tools", PortableJSON(), nullable=False),
        sa.Column("sla", sa.Unicode(120), nullable=True),
        sa.Column("duration_min", sa.Integer(), nullable=True),
        sa.Column("next", PortableJSON(), nullable=False),
        *_ts(),
    )
    op.create_index("ix_org_process_steps_process_id", "org_process_steps", ["process_id"])


def downgrade() -> None:
    op.drop_table("org_process_steps")
    op.drop_table("org_processes")
    op.drop_table("org_person_agents")
    op.drop_table("org_people")
    op.drop_table("org_positions")
    op.drop_table("org_units")
