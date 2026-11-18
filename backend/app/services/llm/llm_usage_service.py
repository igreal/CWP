"""Persistencia de uso LLM y cálculo de coste estimado.

Una fila por llamada. El coste se denormaliza con la tarifa vigente y
se puede recalcular desde tokens × catálogo versionado.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.models.llm_usage import (
    LLM_SURFACE_CHAT,
    LLM_SURFACE_CYCLE,
    LLM_SURFACES,
    LlmPriceVersion,
    LlmUsageEvent,
)

logger = get_logger(__name__)

_MILLION = Decimal("1000000")
_COST_QUANT = Decimal("0.00000001")

# Tarifas semilla (USD / 1M tokens, tarifa pública Global). Editables; no son factura de Azure.
# Arrancan en SEED_EFFECTIVE_FROM para que los eventos anteriores al alta también se costeen.
SEED_EFFECTIVE_FROM = datetime(2026, 1, 1)
DEFAULT_PRICE_ROWS: tuple[dict[str, Any], ...] = (
    {"deployment": "gpt-5.4-mini", "input_per_1m": "0.750000", "output_per_1m": "4.500000", "cached_per_1m": "0.075000"},
    {"deployment": "gpt-4.1-mini", "input_per_1m": "0.400000", "output_per_1m": "1.600000", "cached_per_1m": "0.100000"},
    {"deployment": "gpt-4.1", "input_per_1m": "2.000000", "output_per_1m": "8.000000", "cached_per_1m": "0.500000"},
    {"deployment": "gpt-4o-mini", "input_per_1m": "0.150000", "output_per_1m": "0.600000", "cached_per_1m": "0.075000"},
)


@dataclass
class LlmUsageContext:
    db: Session
    surface: str
    agent_id: str | None = None
    user_id: str | None = None
    run_id: str | None = None
    conversation_id: str | None = None
    dry_run: bool = False
    deployment: str | None = None


def _attr(obj: Any, *names: str) -> Any:
    if obj is None:
        return None
    for name in names:
        if isinstance(obj, dict) and name in obj:
            return obj[name]
        if hasattr(obj, name):
            return getattr(obj, name)
    return None


def _as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def extract_usage(response: Any) -> dict[str, int | None]:
    """Normaliza usage de Azure OpenAI / SDK (objeto o dict)."""
    usage = _attr(response, "usage")
    empty = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "cached_tokens": None,
        "reasoning_tokens": None,
    }
    if usage is None:
        return empty

    prompt = _as_int(_attr(usage, "prompt_tokens", "input_tokens")) or 0
    completion = _as_int(_attr(usage, "completion_tokens", "output_tokens")) or 0
    total = _as_int(_attr(usage, "total_tokens"))
    if total is None:
        total = prompt + completion

    prompt_details = _attr(usage, "prompt_tokens_details")
    cached = _as_int(_attr(prompt_details, "cached_tokens") if prompt_details is not None else None)
    if cached is None:
        cached = _as_int(_attr(usage, "cached_tokens"))

    completion_details = _attr(usage, "completion_tokens_details")
    reasoning = _as_int(
        _attr(completion_details, "reasoning_tokens") if completion_details is not None else None
    )
    if reasoning is None:
        reasoning = _as_int(_attr(usage, "reasoning_tokens"))

    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": total,
        "cached_tokens": cached,
        "reasoning_tokens": reasoning,
    }


def extract_finish_reason(response: Any) -> str | None:
    choices = _attr(response, "choices") or []
    if not choices:
        return None
    first = choices[0]
    reason = _attr(first, "finish_reason")
    return str(reason) if reason else None


def extract_request_id(response: Any) -> str | None:
    value = _attr(response, "id")
    return str(value) if value else None


def extract_response_model(response: Any) -> str | None:
    value = _attr(response, "model")
    text = (str(value).strip() if value else "") or ""
    return text or None


def resolve_price(
    db: Session,
    deployment: str | None,
    *,
    at: datetime | None = None,
) -> LlmPriceVersion | None:
    name = (deployment or "").strip()
    if not name:
        return None
    when = at or datetime.utcnow()
    return (
        db.query(LlmPriceVersion)
        .filter(
            LlmPriceVersion.deployment == name,
            LlmPriceVersion.effective_from <= when,
            or_(LlmPriceVersion.effective_to.is_(None), LlmPriceVersion.effective_to > when),
        )
        .order_by(LlmPriceVersion.effective_from.desc())
        .first()
    )


def compute_cost(
    usage: dict[str, int | None],
    price: LlmPriceVersion,
) -> Decimal:
    prompt = Decimal(usage.get("prompt_tokens") or 0)
    completion = Decimal(usage.get("completion_tokens") or 0)
    cached = Decimal(usage.get("cached_tokens") or 0)
    if cached > prompt:
        cached = prompt
    billed_input = prompt - cached
    input_rate = Decimal(price.input_per_1m)
    output_rate = Decimal(price.output_per_1m)
    cached_rate = Decimal(price.cached_per_1m) if price.cached_per_1m is not None else input_rate
    raw = (billed_input / _MILLION) * input_rate
    raw += (cached / _MILLION) * cached_rate
    raw += (completion / _MILLION) * output_rate
    return raw.quantize(_COST_QUANT, rounding=ROUND_HALF_UP)


def record_llm_usage(
    db: Session,
    response: Any,
    *,
    surface: str,
    latency_ms: int,
    agent_id: str | None = None,
    user_id: str | None = None,
    run_id: str | None = None,
    conversation_id: str | None = None,
    dry_run: bool = False,
    at: datetime | None = None,
    deployment: str | None = None,
) -> LlmUsageEvent:
    if surface not in LLM_SURFACES:
        raise ValueError(f"surface LLM desconocida: {surface}")

    usage = extract_usage(response)
    deployment = (deployment or settings.AZURE_OPENAI_DEPLOYMENT or "").strip() or None
    when = at or datetime.utcnow()
    price = resolve_price(db, deployment, at=when)
    cost = compute_cost(usage, price) if price is not None else None

    # G10: tipo fijo USD→EUR por empresa (tenant_governance.eur_per_usd)
    cost_eur = None
    if cost is not None:
        try:
            from app.core.tenancy import current_tenant_id
            from app.services.governance_service import get_governance
            tid = current_tenant_id()
            if tid:
                cost_eur = round(cost * get_governance(db, tid).eur_per_usd, 8)
        except Exception:  # noqa: BLE001 — la conversión nunca tumba el registro
            cost_eur = None

    event = LlmUsageEvent(
        agent_id=str(agent_id) if agent_id else None,
        user_id=str(user_id) if user_id else None,
        surface=surface,
        run_id=str(run_id) if run_id else None,
        conversation_id=str(conversation_id) if conversation_id else None,
        deployment=deployment,
        response_model=extract_response_model(response),
        prompt_tokens=int(usage["prompt_tokens"] or 0),
        completion_tokens=int(usage["completion_tokens"] or 0),
        total_tokens=int(usage["total_tokens"] or 0),
        cached_tokens=usage["cached_tokens"],
        reasoning_tokens=usage["reasoning_tokens"],
        latency_ms=max(0, int(latency_ms)),
        finish_reason=extract_finish_reason(response),
        request_id=extract_request_id(response),
        estimated_cost=cost,
        cost_eur=cost_eur,
        currency=price.currency if price is not None else None,
        price_version_id=str(price.id) if price is not None else None,
        dry_run=bool(dry_run),
        created_at=when,
    )
    db.add(event)
    return event


def maybe_record_llm_usage(response: Any, ctx: LlmUsageContext | None, *, latency_ms: int) -> None:
    """No debe tumbar el turno si falla la telemetría."""
    if ctx is None:
        return
    try:
        record_llm_usage(
            ctx.db,
            response,
            surface=ctx.surface,
            latency_ms=latency_ms,
            agent_id=ctx.agent_id,
            user_id=ctx.user_id,
            run_id=ctx.run_id,
            conversation_id=ctx.conversation_id,
            dry_run=ctx.dry_run,
            deployment=ctx.deployment,
        )
    except Exception:
        logger.exception("No se pudo persistir el uso LLM")


def ensure_default_llm_prices(db: Session) -> int:
    """Inserta tarifas semilla si el deployment aún no tiene versión.

    Un deployment sin tarifa conocida NO recibe una tarifa inventada: sus
    llamadas quedan sin coste y el Centro de mando las marca como sin tarifa.
    """
    created = 0
    known = {row.deployment for row in db.query(LlmPriceVersion.deployment).distinct()}
    for row in DEFAULT_PRICE_ROWS:
        if row["deployment"] in known:
            continue
        db.add(
            LlmPriceVersion(
                deployment=row["deployment"],
                input_per_1m=Decimal(row["input_per_1m"]),
                output_per_1m=Decimal(row["output_per_1m"]),
                cached_per_1m=Decimal(row["cached_per_1m"]) if row.get("cached_per_1m") else None,
                currency="USD",
                effective_from=SEED_EFFECTIVE_FROM,
            )
        )
        created += 1
        known.add(row["deployment"])
    # Modelo local (Ollama / OpenAI-compatible): coste por token 0, registrado para que
    # el Centro de mando no lo marque como «sin tarifa». Editable desde Ajustes.
    from app.core.config import settings as _settings

    local_model = (_settings.llm_default_model or "").strip()
    if not _settings.llm_is_azure and local_model and local_model not in known:
        db.add(
            LlmPriceVersion(
                deployment=local_model,
                input_per_1m=Decimal("0"),
                output_per_1m=Decimal("0"),
                cached_per_1m=None,
                currency="USD",
                effective_from=SEED_EFFECTIVE_FROM,
            )
        )
        created += 1
        known.add(local_model)
    if created:
        db.flush()
    return created


def recalculate_usage_costs(db: Session, *, deployment: str | None = None) -> int:
    """Recalcula el coste de los eventos con la tarifa vigente en su fecha.

    Se usa tras corregir o dar de alta una tarifa. Devuelve los eventos tocados.
    """
    query = db.query(LlmUsageEvent).filter(LlmUsageEvent.deployment.isnot(None))
    if deployment:
        query = query.filter(LlmUsageEvent.deployment == deployment.strip())
    updated = 0
    for event in query.all():
        price = resolve_price(db, event.deployment, at=event.created_at)
        usage = {
            "prompt_tokens": event.prompt_tokens,
            "completion_tokens": event.completion_tokens,
            "cached_tokens": event.cached_tokens,
        }
        event.estimated_cost = compute_cost(usage, price) if price is not None else None
        event.currency = price.currency if price is not None else None
        event.price_version_id = str(price.id) if price is not None else None
        updated += 1
    return updated


def list_price_versions(db: Session) -> list[LlmPriceVersion]:
    return (
        db.query(LlmPriceVersion)
        .order_by(LlmPriceVersion.deployment.asc(), LlmPriceVersion.effective_from.desc())
        .all()
    )


def create_price_version(
    db: Session,
    *,
    deployment: str,
    input_per_1m: Decimal,
    output_per_1m: Decimal,
    cached_per_1m: Decimal | None,
    currency: str = "USD",
    effective_from: datetime | None = None,
) -> LlmPriceVersion:
    name = deployment.strip()
    if not name:
        raise ValueError("deployment obligatorio")
    when = effective_from or datetime.utcnow()
    current = resolve_price(db, name, at=when)
    if current is not None and current.effective_to is None:
        current.effective_to = when
    row = LlmPriceVersion(
        deployment=name,
        input_per_1m=input_per_1m,
        output_per_1m=output_per_1m,
        cached_per_1m=cached_per_1m,
        currency=(currency or "USD").strip().upper()[:3],
        effective_from=when,
    )
    db.add(row)
    db.flush()
    return row


def price_version_out(row: LlmPriceVersion) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "deployment": row.deployment,
        "input_per_1m": float(row.input_per_1m),
        "output_per_1m": float(row.output_per_1m),
        "cached_per_1m": float(row.cached_per_1m) if row.cached_per_1m is not None else None,
        "currency": row.currency,
        "effective_from": row.effective_from,
        "effective_to": row.effective_to,
        "created_at": row.created_at,
        "active": row.effective_to is None,
    }


__all__ = [
    "LLM_SURFACE_CHAT",
    "LLM_SURFACE_CYCLE",
    "LlmUsageContext",
    "compute_cost",
    "create_price_version",
    "ensure_default_llm_prices",
    "extract_usage",
    "list_price_versions",
    "maybe_record_llm_usage",
    "price_version_out",
    "recalculate_usage_costs",
    "record_llm_usage",
    "resolve_price",
]
