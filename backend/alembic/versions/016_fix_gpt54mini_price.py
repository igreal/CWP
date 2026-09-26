"""Tarifa real de gpt-5.4-mini y recálculo del coste histórico.

Hasta ahora, un deployment sin tarifa semilla recibía la de gpt-4.1-mini
(0,40 / 1,60 / 0,10 USD por 1M). gpt-5.4-mini cuesta 0,75 / 4,50 / 0,075.
Se corrige la versión existente, se ancla al 01/01/2026 para cubrir el
histórico y se recalcula el coste de sus eventos.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "016_fix_gpt54mini_price"
down_revision: Union[str, None] = "015_llm_usage"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DEPLOYMENT = "gpt-5.4-mini"
_INPUT = Decimal("0.750000")
_OUTPUT = Decimal("4.500000")
_CACHED = Decimal("0.075000")
_FROM = datetime(2026, 1, 1)
_MILLION = Decimal("1000000")
_QUANT = Decimal("0.00000001")


def _cost(prompt: int, completion: int, cached: int | None) -> Decimal:
    prompt_d = Decimal(prompt or 0)
    cached_d = min(Decimal(cached or 0), prompt_d)
    raw = (prompt_d - cached_d) / _MILLION * _INPUT
    raw += cached_d / _MILLION * _CACHED
    raw += Decimal(completion or 0) / _MILLION * _OUTPUT
    return raw.quantize(_QUANT, rounding=ROUND_HALF_UP)


_PRICE = sa.Numeric(14, 6)
_COST = sa.Numeric(18, 8)


def _price_sql(sql: str):
    return sa.text(sql).bindparams(
        sa.bindparam("i", type_=_PRICE),
        sa.bindparam("o", type_=_PRICE),
        sa.bindparam("c", type_=_PRICE),
    )


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text("SELECT id FROM llm_price_versions WHERE deployment = :d"),
        {"d": _DEPLOYMENT},
    ).fetchall()

    if rows:
        # Todas las versiones previas eran la tarifa prestada: se sustituyen por una sola vigente.
        keep_id = rows[0][0]
        for (row_id,) in rows[1:]:
            bind.execute(
                sa.text("UPDATE llm_usage_events SET price_version_id = NULL WHERE price_version_id = :id"),
                {"id": row_id},
            )
            bind.execute(sa.text("DELETE FROM llm_price_versions WHERE id = :id"), {"id": row_id})
        bind.execute(
            _price_sql(
                "UPDATE llm_price_versions SET input_per_1m = :i, output_per_1m = :o, "
                "cached_per_1m = :c, currency = 'USD', effective_from = :f, effective_to = NULL "
                "WHERE id = :id"
            ),
            {"i": _INPUT, "o": _OUTPUT, "c": _CACHED, "f": _FROM, "id": keep_id},
        )
    else:
        keep_id = str(uuid.uuid4())
        bind.execute(
            _price_sql(
                "INSERT INTO llm_price_versions "
                "(id, deployment, input_per_1m, output_per_1m, cached_per_1m, currency, "
                "effective_from, effective_to, created_at) "
                "VALUES (:id, :d, :i, :o, :c, 'USD', :f, NULL, :now)"
            ),
            {
                "id": keep_id,
                "d": _DEPLOYMENT,
                "i": _INPUT,
                "o": _OUTPUT,
                "c": _CACHED,
                "f": _FROM,
                "now": datetime.utcnow(),
            },
        )

    events = bind.execute(
        sa.text(
            "SELECT id, prompt_tokens, completion_tokens, cached_tokens "
            "FROM llm_usage_events WHERE deployment = :d"
        ),
        {"d": _DEPLOYMENT},
    ).fetchall()
    for event_id, prompt, completion, cached in events:
        bind.execute(
            sa.text(
                "UPDATE llm_usage_events SET estimated_cost = :cost, currency = 'USD', "
                "price_version_id = :pv WHERE id = :id"
            ).bindparams(sa.bindparam("cost", type_=_COST)),
            {"cost": _cost(prompt, completion, cached), "pv": keep_id, "id": event_id},
        )


def downgrade() -> None:
    # Corrección de datos: no se restaura la tarifa prestada.
    pass
