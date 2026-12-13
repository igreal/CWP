"""
Sistema de rate limiting usando Redis directamente.
Reemplaza slowapi para tener control total sobre el almacenamiento y comportamiento.

Implementa algoritmo sliding window para rate limiting preciso.
"""
import time
import re
import threading
from collections import deque
from typing import Optional, Tuple
from fastapi import HTTPException, status
from app.core.logger import get_logger, ErrorCodes
from app.core.circuit_breaker import redis_circuit_breaker, CircuitBreakerOpenError

logger = get_logger(__name__)

# El cliente Redis compartido vive en security y se resuelve perezoso: si el
# arranque coincidió con Redis aún iniciando, aquí se reintenta con backoff.
from app.core.security import get_redis_client

# Fallback en proceso cuando Redis no responde: misma ventana deslizante a nivel
# de réplica. Mantiene la protección contra fuerza bruta sin tumbar el servicio.
_mem_lock = threading.Lock()
_mem_buckets: dict[str, deque] = {}
_MEM_MAX_KEYS = 20000


def _apply_memory_rate_limit(key: str, limit_count: int, window_seconds: int,
                             error_message: str) -> None:
    now = time.monotonic()
    with _mem_lock:
        ts = _mem_buckets.get(key)
        if ts is None:
            if len(_mem_buckets) >= _MEM_MAX_KEYS:
                _mem_buckets.clear()
            ts = _mem_buckets[key] = deque()
        cutoff = now - window_seconds
        while ts and ts[0] < cutoff:
            ts.popleft()
        if len(ts) >= limit_count:
            retry_after = max(1, int(ts[0] + window_seconds - now))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=error_message,
                headers={"Retry-After": str(retry_after)}
            )
        ts.append(now)


def parse_limit_string(limit: str) -> Tuple[int, int]:
    """
    Parsea un string de límite en formato "N/period" (ej: "10/minute", "100/hour").
    
    Args:
        limit: String en formato "N/period" donde period puede ser:
               - second, sec, s
               - minute, min, m
               - hour, hr, h
               - day, d
    
    Returns:
        Tupla (limit_count, window_seconds)
    
    Raises:
        ValueError: Si el formato no es válido
    """
    # Patrón para parsear "10/minute", "100/hour", etc.
    pattern = r'^(\d+)/(second|sec|s|minute|min|m|hour|hr|h|day|d)$'
    match = re.match(pattern, limit.lower())
    
    if not match:
        raise ValueError(f"Formato de límite inválido: {limit}. Use formato 'N/period' (ej: '10/minute')")
    
    count = int(match.group(1))
    period = match.group(2)
    
    # Convertir periodo a segundos
    period_map = {
        'second': 1, 'sec': 1, 's': 1,
        'minute': 60, 'min': 60, 'm': 60,
        'hour': 3600, 'hr': 3600, 'h': 3600,
        'day': 86400, 'd': 86400
    }
    
    window_seconds = period_map.get(period)
    if not window_seconds:
        raise ValueError(f"Período no reconocido: {period}")
    
    return count, window_seconds


async def check_rate_limit(
    key: str,
    limit: str,
    error_message: str = "Demasiados intentos. Intenta más tarde.",
    fail_open: bool = True
) -> None:
    """
    Verifica rate limiting usando Redis con algoritmo sliding window.
    
    Args:
        key: Clave única para el rate limit (ej: "login:IP:email:ua")
        limit: Límite en formato "N/period" (ej: "10/minute", "100/hour")
        error_message: Mensaje de error personalizado
        fail_open: Si True, permite el request si Redis no está disponible (por defecto)
                   Si False, rechaza el request si Redis no está disponible
        
    Raises:
        HTTPException: Si se excede el límite (429) o si Redis falla y fail_open=False (503)
    """
    # Parsear límite
    try:
        limit_count, window_seconds = parse_limit_string(limit)
    except ValueError as e:
        logger.error(f"Error al parsear límite de rate limiting: {e}", ErrorCodes.RATE_LIMIT_REDIS_ERROR)
        # Si el formato es inválido, permitir el request (no bloquear por error de configuración)
        return
    
    # Si Redis no está disponible
    client = get_redis_client()
    if not client:
        if fail_open:
            logger.warning(
                "Redis no disponible para rate limiting, usando fallback en memoria (fail open)",
                ErrorCodes.RATE_LIMIT_REDIS_ERROR
            )
            _apply_memory_rate_limit(key, limit_count, window_seconds, error_message)
            return
        else:
            logger.error(
                "Redis no disponible para rate limiting, rechazando request (fail closed)",
                ErrorCodes.RATE_LIMIT_REDIS_ERROR
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio temporalmente no disponible. Intenta más tarde."
            )
    
    # Clave de Redis para el rate limit
    redis_key = f"rate_limit:{key}"
    
    try:
        # Usar circuit breaker para proteger contra fallos de Redis
        result = redis_circuit_breaker.call(_check_rate_limit_internal, redis_key, limit_count, window_seconds, client)
        
        if not result['allowed']:
            # Calcular tiempo hasta que expire el siguiente intento
            retry_after = result.get('retry_after', window_seconds)
            
            logger.warning(
                f"Rate limit excedido para clave: {key[:50]}...",
                ErrorCodes.AUTH_RATE_LIMIT_EXCEEDED,
                extra_data={
                    "key_prefix": key[:50],
                    "limit": limit,
                    "retry_after": retry_after
                }
            )
            
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=error_message,
                headers={"Retry-After": str(retry_after)}
            )
        
        # Log de éxito (solo en debug para no saturar logs)
        logger.debug(
            f"Rate limit check passed: {key[:50]}...",
            extra_data={"key_prefix": key[:50], "limit": limit, "current_count": result.get('current_count', 0)}
        )
        
    except CircuitBreakerOpenError:
        # Circuit breaker abierto - Redis está fallando
        if fail_open:
            logger.warning(
                "Circuit breaker Redis abierto, usando fallback en memoria (fail open)",
                ErrorCodes.RATE_LIMIT_REDIS_ERROR
            )
            _apply_memory_rate_limit(key, limit_count, window_seconds, error_message)
            return
        else:
            logger.error(
                "Circuit breaker Redis abierto, rechazando request (fail closed)",
                ErrorCodes.RATE_LIMIT_REDIS_ERROR
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio temporalmente no disponible. Intenta más tarde."
            )
    except HTTPException:
        # Re-lanzar HTTPException (429)
        raise
    except Exception as e:
        # Error inesperado
        logger.error(
            f"Error inesperado en rate limiting: {str(e)}",
            ErrorCodes.RATE_LIMIT_REDIS_ERROR,
            exc_info=e
        )
        if fail_open:
            logger.warning("Permitiendo request debido a error (fail open)")
            _apply_memory_rate_limit(key, limit_count, window_seconds, error_message)
            return
        else:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio temporalmente no disponible. Intenta más tarde."
            )


def _check_rate_limit_internal(redis_key: str, limit_count: int, window_seconds: int, client) -> dict:
    """
    Función interna que realiza la verificación de rate limit usando Redis.
    Usa algoritmo sliding window con sorted set.

    Args:
        redis_key: Clave de Redis para el rate limit
        limit_count: Número máximo de intentos permitidos
        window_seconds: Ventana de tiempo en segundos
        client: Cliente Redis ya resuelto
    
    Returns:
        Dict con:
        - allowed: bool - Si el request está permitido
        - current_count: int - Número actual de intentos en la ventana
        - retry_after: int - Segundos hasta que se puede intentar de nuevo (si no está permitido)
    """
    now = time.time()
    window_start = now - window_seconds
    
    # Limpiar timestamps antiguos (fuera de la ventana)
    client.zremrangebyscore(redis_key, 0, window_start)

    # Contar intentos actuales en la ventana
    current_count = client.zcard(redis_key)

    if current_count >= limit_count:
        # Calcular tiempo hasta que expire el intento más antiguo
        oldest_entries = client.zrange(redis_key, 0, 0, withscores=True)
        if oldest_entries:
            oldest_timestamp = oldest_entries[0][1]
            # Tiempo hasta que expire el intento más antiguo + ventana completa
            retry_after = int(oldest_timestamp + window_seconds - now) + 1
            # Asegurar que retry_after sea positivo
            retry_after = max(1, retry_after)
        else:
            # Si no hay entradas (no debería pasar), usar la ventana completa
            retry_after = window_seconds
        
        return {
            'allowed': False,
            'current_count': current_count,
            'retry_after': retry_after
        }
    
    # Agregar timestamp actual al sorted set
    # Usar timestamp como score y como member (para evitar duplicados exactos)
    member = str(now)
    client.zadd(redis_key, {member: now})

    # Establecer expiración en la clave (limpieza automática)
    # Usar window_seconds + margen de seguridad
    client.expire(redis_key, window_seconds + 60)
    
    return {
        'allowed': True,
        'current_count': current_count + 1,
        'retry_after': 0
    }


def clear_rate_limit_key(key: str) -> bool:
    """
    Limpia una clave de rate limiting de Redis.
    Útil para debugging o reset manual.
    
    Args:
        key: Clave de rate limiting (sin prefijo "rate_limit:")
    
    Returns:
        True si se eliminó correctamente, False si hubo error
    """
    client = get_redis_client()
    if not client:
        return False

    try:
        redis_key = f"rate_limit:{key}"
        deleted = redis_circuit_breaker.call(lambda: client.delete(redis_key))
        return deleted > 0
    except Exception as e:
        logger.warning(f"Error al limpiar clave de rate limiting: {e}")
        return False


def get_rate_limit_info(key: str) -> Optional[dict]:
    """
    Obtiene información sobre el estado actual de rate limiting para una clave.
    Útil para debugging y monitoreo.
    
    Args:
        key: Clave de rate limiting (sin prefijo "rate_limit:")
    
    Returns:
        Dict con información del rate limit o None si hay error
    """
    client = get_redis_client()
    if not client:
        return None

    try:
        redis_key = f"rate_limit:{key}"
        now = time.time()

        # Obtener todas las entradas
        entries = redis_circuit_breaker.call(
            lambda: client.zrange(redis_key, 0, -1, withscores=True)
        )

        # Obtener TTL
        ttl = redis_circuit_breaker.call(lambda: client.ttl(redis_key))
        
        return {
            'key': key,
            'current_count': len(entries),
            'entries': [{'timestamp': ts, 'age_seconds': now - ts} for _, ts in entries],
            'ttl_seconds': ttl if ttl > 0 else None
        }
    except Exception as e:
        logger.warning(f"Error al obtener información de rate limiting: {e}")
        return None


