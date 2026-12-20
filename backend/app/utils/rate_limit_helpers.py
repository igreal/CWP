"""
Funciones helper para rate limiting.
Elimina duplicación de código en la aplicación de rate limiting.

NOTA: Este módulo ahora usa Redis directamente en lugar de slowapi para tener
control total sobre el almacenamiento y comportamiento del rate limiting.
"""
from fastapi import Request, HTTPException, status
from app.core.logger import get_logger, ErrorCodes
from app.utils.rate_limit_redis import check_rate_limit
from typing import Callable

logger = get_logger(__name__)


def apply_rate_limit_sync(
    request: Request,
    limit: str,
    key_func: Callable[[], str],
    error_message: str = "Demasiados intentos. Intenta más tarde.",
    fail_open: bool = True
) -> None:
    """Versión síncrona de :func:`apply_rate_limit` para endpoints ``def``.

    ``check_rate_limit`` es ``async`` pero no contiene awaits reales (Redis es
    síncrono por debajo), así que basta ejecutarla en un loop nuevo del hilo
    worker donde corre el endpoint."""
    import asyncio

    coro = check_rate_limit(
        key=key_func(), limit=limit,
        error_message=error_message, fail_open=fail_open)
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(coro)          # hilo del threadpool: sin loop → loop nuevo
    else:
        coro.close()
        raise RuntimeError("apply_rate_limit_sync no debe llamarse desde el event loop")


async def apply_rate_limit(
    request: Request,
    limit: str,
    key_func: Callable[[], str],
    error_message: str = "Demasiados intentos. Intenta más tarde.",
    fail_open: bool = True
) -> None:
    """
    Aplica rate limiting a un request de forma centralizada usando Redis.
    
    Args:
        request: Request de FastAPI
        limit: Límite de rate limiting en formato "N/period" (ej: "10/minute", "100/hour")
        key_func: Función que retorna la clave para rate limiting
        error_message: Mensaje de error personalizado
        fail_open: Si True, permite el request si Redis no está disponible (por defecto)
                   Si False, rechaza el request si Redis no está disponible
        
    Raises:
        HTTPException: Si se excede el límite (429) o si Redis falla y fail_open=False (503)
    """
    try:
        # Obtener clave de rate limiting
        rate_limit_key = key_func()
        
        # Aplicar rate limiting usando Redis directamente
        await check_rate_limit(
            key=rate_limit_key,
            limit=limit,
            error_message=error_message,
            fail_open=fail_open
        )
        
        # Log de éxito (solo en debug para no saturar logs)
        logger.debug(
            f"Rate limit check passed",
            extra_data={
                "key_prefix": rate_limit_key[:50] if rate_limit_key else "unknown",
                "limit": limit,
                "endpoint": request.url.path
            }
        )
        
    except HTTPException:
        # Re-lanzar HTTPException (429 o 503)
        raise
    except Exception as e:
        # Error inesperado
        logger.error(
            f"Error inesperado en rate limiting: {str(e)}",
            ErrorCodes.RATE_LIMIT_REDIS_ERROR,
            exc_info=e,
            extra_data={
                "endpoint": request.url.path,
                "limit": limit
            }
        )
        
        if fail_open:
            logger.warning("Permitiendo request debido a error (fail open)")
            return
        else:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio temporalmente no disponible. Intenta más tarde."
            )

