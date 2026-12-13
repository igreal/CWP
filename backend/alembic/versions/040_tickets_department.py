"""CWP10: tickets — segregación por departamento (DepartmentShared).

El ticket copia el ``department_id`` de su proyecto al crearse; los tickets de
proyectos generales (department_id NULL) los ven todos los departamentos.
Backfill desde ``ticket_projects`` y política RLS restrictiva como en 027.

Revision ID: 040_tickets_department
Revises: 039_tickets_reporting
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID

revision: str = "040_tickets_department"
down_revision: Union[str, None] = "039_tickets_reporting"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEPT_POLICY = "cwp_department_isolation"


def upgrade() -> None:
    bind = op.get_bind()
    with op.batch_alter_table("tickets") as batch:
        batch.add_column(sa.Column(
            "department_id", GUID(),
            sa.ForeignKey("departments.id", ondelete="CASCADE"), nullable=True))
    op.create_index("ix_tickets_department_id", "tickets", ["department_id"])

    # Backfill: el ticket hereda el departamento de su proyecto.
    bind.execute(sa.text(
        "UPDATE tickets SET department_id = p.department_id "
        "FROM ticket_projects p WHERE tickets.project_id = p.id"
    ))

    if bind.dialect.name.startswith("postgres"):
        cond = (
            "(current_setting('app.bypass_rls', true) = 'on' "
            "OR coalesce(current_setting('app.department_id', true), '') = '' "
            "OR department_id::text = current_setting('app.department_id', true) "
            "OR department_id IS NULL)"
        )
        bind.execute(sa.text(f"DROP POLICY IF EXISTS {DEPT_POLICY} ON tickets"))
        bind.execute(sa.text(
            f"CREATE POLICY {DEPT_POLICY} ON tickets AS RESTRICTIVE USING {cond} WITH CHECK {cond}"))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name.startswith("postgres"):
        bind.execute(sa.text(f"DROP POLICY IF EXISTS {DEPT_POLICY} ON tickets"))
    op.drop_index("ix_tickets_department_id", table_name="tickets")
    with op.batch_alter_table("tickets") as batch:
        batch.drop_column("department_id")
