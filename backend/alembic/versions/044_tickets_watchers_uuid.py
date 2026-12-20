"""CWP10: tickets — normaliza ``tickets.watchers`` a refs uuid válidas.

Antes de que ``POST /{id}/vigilancia`` resolviera el ref a uuid, se almacenaban
cadenas arbitrarias (emails, ids de otro tenant) que llegaban a
``agent_notices.user_id`` (FK uuid) y rompían la notificación del ticket. La
app ya filtra en ``_notify_users``; esta migración limpia el dato histórico:
se conservan solo las entradas ``{tipo:"usuario", ref:<uuid de miembro activo
del tenant>}`` y cualquier watcher de ``tipo`` != 'usuario'.

Revision ID: 044_tickets_watchers_uuid
Revises: 043_tickets_perf_idx
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "044_tickets_watchers_uuid"
down_revision: Union[str, None] = "043_tickets_perf_idx"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UUID_RE = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"


def upgrade() -> None:
    op.execute(
        f"""UPDATE tickets t SET watchers = COALESCE((
                SELECT jsonb_agg(elem)
                FROM jsonb_array_elements(t.watchers) elem
                WHERE elem->>'tipo' <> 'usuario'
                   OR (elem->>'tipo' IS NULL)
                   OR ((elem->>'ref') ~* '{_UUID_RE}'
                       AND EXISTS (SELECT 1 FROM tenant_memberships m
                                   WHERE m.tenant_id = t.tenant_id
                                     AND m.user_id = (elem->>'ref')::uuid
                                     AND m.is_active))
            ), '[]'::jsonb)
            WHERE t.watchers IS NOT NULL AND t.watchers <> '[]'::jsonb"""
    )


def downgrade() -> None:
    pass  # limpieza de datos: no reversible ni necesaria
