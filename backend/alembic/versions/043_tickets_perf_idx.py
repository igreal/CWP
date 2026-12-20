"""CWP10: tickets — índices para los barridos del ticker y las colas SLA.

- ``ix_tickets_sla_resp_open`` / ``ix_tickets_sla_reso_open``: parciales sobre
  plazos SLA aún no incumplidos. ``mark_due_breaches`` recorre esa franja cada
  tick del worker y el predicado de cola ``sla=incumplido`` la usa igualmente;
  sin índice el barrido era un seq scan de ``tickets`` por tenant.
- ``ix_tickets_due_at``: el trigger ``al_vencer`` consulta ``due_at`` en una
  ventana de 15 minutos cada tick.

Revision ID: 043_tickets_perf_idx
Revises: 042_tickets_colas_grupos
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "043_tickets_perf_idx"
down_revision: Union[str, None] = "042_tickets_colas_grupos"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_tickets_sla_resp_open", "tickets", ["sla_response_due"],
        postgresql_where=sa.text("sla_response_breached IS NOT TRUE"),
    )
    op.create_index(
        "ix_tickets_sla_reso_open", "tickets", ["sla_resolution_due"],
        postgresql_where=sa.text("sla_resolution_breached IS NOT TRUE"),
    )
    op.create_index(
        "ix_tickets_due_at", "tickets", ["due_at"],
        postgresql_where=sa.text("due_at IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_tickets_due_at", table_name="tickets")
    op.drop_index("ix_tickets_sla_reso_open", table_name="tickets")
    op.drop_index("ix_tickets_sla_resp_open", table_name="tickets")
