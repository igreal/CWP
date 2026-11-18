"""Magic link de acceso: token de un solo uso guardado en Redis.

El valor almacenado es ``{user_id}:{tenant_id|''}`` — la empresa viaja con el
token porque el enlace del correo apunta al backend público (be-cwp), que puede
no resolver empresa por subdominio; al verificar se usa la del token.
"""
from __future__ import annotations

import secrets
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from app.core.circuit_breaker import CircuitBreakerOpenError, redis_circuit_breaker
from app.core.config import settings
from app.core.logger import ErrorCodes, get_logger
from app.core.security import get_redis_client, redis_client
from app.core.tenancy import current_tenant_id

logger = get_logger(__name__)

_KEY = "magic_link:{}"
DEFAULT_TTL_SECONDS = 15 * 60


def _ttl() -> int:
    return int(getattr(settings, "MAGIC_LINK_TOKEN_EXPIRE_SECONDS", DEFAULT_TTL_SECONDS))


def create_token(user_id: str, tenant_id: Optional[str] = None) -> str:
    """Emite un token de magic link para el usuario en la empresa dada (o la del contexto)."""
    token = secrets.token_urlsafe(32)
    tid = tenant_id or current_tenant_id() or ""
    if not get_redis_client():
        logger.error("Redis no disponible para magic link", ErrorCodes.REDIS_CONNECTION_ERROR)
        raise RuntimeError("Servicio temporalmente no disponible")
    try:
        redis_circuit_breaker.call(
            lambda: redis_client.setex(_KEY.format(token), _ttl(), f"{user_id}:{tid}")
        )
    except CircuitBreakerOpenError:
        logger.error("Circuit breaker Redis abierto para magic link", ErrorCodes.REDIS_CONNECTION_ERROR)
        raise RuntimeError("Servicio temporalmente no disponible")
    return token


def consume_token(token: str) -> Optional[Tuple[str, Optional[str]]]:
    """Lee y borra el token (un solo uso). Devuelve (user_id, tenant_id|None) o None."""
    if not get_redis_client() or not token:
        return None
    key = _KEY.format(token)
    try:
        value = redis_circuit_breaker.call(lambda: redis_client.get(key))
        if value:
            redis_circuit_breaker.call(lambda: redis_client.delete(key))
    except (CircuitBreakerOpenError, Exception) as exc:  # noqa: BLE001
        logger.warning(
            "Error al consumir magic link",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=exc if not isinstance(exc, CircuitBreakerOpenError) else None,
        )
        return None
    if not value:
        return None
    user_id, _, tid = str(value).partition(":")
    return user_id, (tid or None)


def verify_url(token: str) -> str:
    """URL absoluta del enlace que recibe el usuario por correo."""
    base = settings.PUBLIC_BACKEND_BASE_URL.strip().rstrip("/")
    return f"{base}/api/auth/magic-link/verify?token={token}"


def user_in_tenant(db: Session, user_id: str, tenant_id: str) -> bool:
    """¿Tiene el usuario membresía activa en esa empresa?"""
    from app.models.tenant import TenantMembership

    return (
        db.query(TenantMembership)
        .filter(
            TenantMembership.user_id == user_id,
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.is_active.is_(True),
        )
        .first()
    ) is not None
