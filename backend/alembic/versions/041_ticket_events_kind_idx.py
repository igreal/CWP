"""CWP10: tickets — índice (kind, ticket_id, created_at) en ticket_events.

Las métricas agregan el event log por ``kind`` (transicion, reapertura,
asignacion, sla_incumplido) agrupado por ticket; con >10k tickets/año el índice
evita escaneos completos en los GROUP BY de ``/metricas/*``.

Revision ID: 041_ticket_events_kind_idx
Revises: 040_tickets_department
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "041_ticket_events_kind_idx"
down_revision: Union[str, None] = "040_tickets_department"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_ticket_events_kind_ticket",
        "ticket_events",
        ["kind", "ticket_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_ticket_events_kind_ticket", table_name="ticket_events")
