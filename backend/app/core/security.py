from datetime import datetime, timedelta, timezone
from threading import Lock
from time import monotonic
from typing import Dict, Optional
from jose import JWTError, jwt
import bcrypt
from fastapi import HTTPException, status
from app.core.config import settings
from app.core.logger import get_logger, ErrorCodes
from app.core.circuit_breaker import redis_circuit_breaker, CircuitBreakerOpenError
from app.core import redis_auth
import redis
import uuid

OAUTH_STATE_TTL_SECONDS = 600

logger = get_logger(__name__)

# Configurar Redis con autenticación si está disponible
# La URL de Redis puede incluir la contraseña en el formato: redis://:password@host:port/db
# O podemos usar REDIS_PASSWORD si está configurado
redis_url = settings.REDIS_URL
if hasattr(settings, 'REDIS_PASSWORD') and settings.REDIS_PASSWORD:
    # Si la URL no tiene contraseña, agregarla
    if '@' not in redis_url.split('://')[1] if '://' in redis_url else True:
        # Formato: redis://:password@host:port/db
        if '://' in redis_url:
            protocol, rest = redis_url.split('://', 1)
            redis_url = f"{protocol}://:{settings.REDIS_PASSWORD}@{rest}"

def validate_redis_ssl():
    """Valida que Redis use SSL (rediss://) en producción"""
    if settings.ENVIRONMENT == "production":
        if not redis_url.startswith("rediss://"):
            # Ocultar la URL completa por seguridad, solo mostrar los primeros caracteres
            url_preview = redis_url[:20] + "..." if len(redis_url) > 20 else redis_url
            error_msg = (
                f"REDIS_URL debe usar rediss:// (SSL) en producción. "
                f"URL actual: {url_preview} (ocultado por seguridad)"
            )
            logger.critical(error_msg, ErrorCodes.REDIS_CONNECTION_ERROR)
            raise ValueError(error_msg)
        
        logger.info("Validación SSL Redis: OK", extra_data={
            "protocol": "rediss",
            "validation": "passed"
        })
    else:
        protocol = redis_url.split("://")[0] if "://" in redis_url else "unknown"
        logger.debug(f"Validación SSL Redis: Modo {settings.ENVIRONMENT}, usando {protocol}")

# Validar SSL antes de conectar
validate_redis_ssl()

def _build_redis_client():
    """Crea el cliente Redis configurado (Entra ID o clave). None si falla."""
    try:
        _redis_kwargs = {
            "decode_responses": True,
            "socket_connect_timeout": 5,
            "socket_timeout": 5,
        }
        # El cache de produccion tiene deshabilitada la autenticacion por clave y
        # solo admite Entra ID. Ver app/core/redis_auth.py.
        if redis_auth.usa_entra_id():
            _redis_kwargs["credential_provider"] = redis_auth.build_credential_provider()
            # Sin credenciales en la URL: el proveedor las aporta en cada conexion.
            _url_conexion = settings.REDIS_URL
        else:
            _url_conexion = redis_url

        client = redis.from_url(_url_conexion, **_redis_kwargs)
        client.ping()
        return client
    except Exception as e:
        logger.error(
            "Error al conectar con Redis",
            ErrorCodes.REDIS_CONNECTION_ERROR,
            exc_info=e
        )
        return None


redis_client = _build_redis_client()
_redis_init_lock = Lock()
_redis_retry_at = 0.0
_REDIS_RETRY_BACKOFF_S = 10.0


def get_redis_client():
    """Cliente Redis del proceso, con reconexión perezosa.

    Si el intento inicial falló (Redis aún no estaba arriba al arrancar el
    contenedor, o un reinicio de Redis), se reintenta como máximo cada
    ``_REDIS_RETRY_BACKOFF_S`` segundos en lugar de quedar ``None`` para
    siempre y dejar la autenticación muerta hasta reiniciar el proceso.
    """
    global redis_client, _redis_retry_at
    if redis_client is not None:
        return redis_client
    if monotonic() < _redis_retry_at:
        return None
    with _redis_init_lock:
        if redis_client is None and monotonic() >= _redis_retry_at:
            _redis_retry_at = monotonic() + _REDIS_RETRY_BACKOFF_S
            redis_client = _build_redis_client()
    return redis_client

_oauth_memory_lock = Lock()
_oauth_memory_expiry_mono: Dict[str, float] = {}
_oauth_memory_warned = False


def _oauth_state_memory_fallback_enabled() -> bool:
    return get_redis_client() is None and settings.APP_SECURITY_MODE == "development"


def _oauth_memory_cleanup_locked(now_mono: float) -> None:
    dead = [k for k, exp in list(_oauth_memory_expiry_mono.items()) if exp <= now_mono]
    for key in dead:
        del _oauth_memory_expiry_mono[key]


def _oauth_memory_store(key: str) -> None:
    global _oauth_memory_warned
    now_mono = monotonic()
    with _oauth_memory_lock:
        _oauth_memory_cleanup_locked(now_mono)
        _oauth_memory_expiry_mono[key] = now_mono + OAUTH_STATE_TTL_SECONDS
        if not _oauth_memory_warned:
            logger.warning(
                "Redis no disponible: estados OAuth en memoria (solo desarrollo)",
                ErrorCodes.REDIS_CONNECTION_ERROR,
            )
            _oauth_memory_warned = True


def _oauth_memory_consume(key: str) -> bool:
    now_mono = monotonic()
    with _oauth_memory_lock:
        _oauth_memory_cleanup_locked(now_mono)
        exp = _oauth_memory_expiry_mono.pop(key, None)
        return exp is not None and exp > now_mono


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica una contraseña contra su hash"""
    try:
        # Asegurar que el hash no tenga espacios en blanco
        hashed_password = hashed_password.strip()
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception as e:
        # Log error pero no exponer detalles
        logger.error(
            "Error técnico al verificar contraseña",
            ErrorCodes.INTERNAL_ERROR,
            exc_info=e
        )
        return False

def get_password_hash(password: str) -> str:
    """Genera hash de contraseña"""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Crea un token JWT"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm="HS256")
    return encoded_jwt

def create_refresh_token() -> str:
    """Crea un refresh token (UUID)"""
    return str(uuid.uuid4())

def store_refresh_token(token: str, user_id: str) -> None:
    """Almacena refresh token en Redis con circuit breaker"""
    if not get_redis_client():
        logger.error("Redis no disponible", ErrorCodes.REDIS_CONNECTION_ERROR)
        raise Exception("Servicio de almacenamiento temporalmente no disponible")
    
    expire_seconds = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    try:
        redis_circuit_breaker.call(
            lambda: redis_client.setex(f"refresh:{token}", expire_seconds, user_id)
        )
    except CircuitBreakerOpenError:
        logger.error("Circuit breaker Redis abierto", ErrorCodes.REDIS_CONNECTION_ERROR)
        raise Exception("Servicio temporalmente no disponible")
    except Exception as e:
        logger.error(
            "Error al almacenar refresh token",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e
        )
        raise

def get_refresh_token_user(token: str) -> Optional[str]:
    """Obtiene el user_id asociado a un refresh token con circuit breaker"""
    if not get_redis_client():
        return None
    
    try:
        return redis_circuit_breaker.call(
            lambda: redis_client.get(f"refresh:{token}")
        )
    except CircuitBreakerOpenError:
        logger.warning("Circuit breaker Redis abierto al obtener refresh token", ErrorCodes.REDIS_CONNECTION_ERROR)
        return None
    except Exception as e:
        logger.error(
            "Error al obtener refresh token",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e
        )
        return None

def delete_refresh_token(token: str) -> None:
    """Elimina un refresh token de Redis con circuit breaker"""
    if not get_redis_client():
        return
    
    try:
        redis_circuit_breaker.call(
            lambda: redis_client.delete(f"refresh:{token}")
        )
    except (CircuitBreakerOpenError, Exception) as e:
        # No fallar si Redis no está disponible, solo loguear
        logger.warning(
            "Error al eliminar refresh token (no crítico)",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e if not isinstance(e, CircuitBreakerOpenError) else None
        )

def blacklist_token(token: str, expires_in: int) -> None:
    """Agrega token a blacklist en Redis con circuit breaker"""
    if not get_redis_client():
        return
    
    try:
        redis_circuit_breaker.call(
            lambda: redis_client.setex(f"blacklist:{token}", expires_in, "1")
        )
    except (CircuitBreakerOpenError, Exception) as e:
        # No fallar si Redis no está disponible, solo loguear
        logger.warning(
            "Error al agregar token a blacklist (no crítico)",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e if not isinstance(e, CircuitBreakerOpenError) else None
        )

def is_token_blacklisted(token: str) -> bool:
    """Verifica si token está en blacklist con circuit breaker"""
    if not get_redis_client():
        # Si Redis no está disponible, no bloquear tokens (fallback seguro)
        return False
    
    try:
        result = redis_circuit_breaker.call(
            lambda: redis_client.exists(f"blacklist:{token}")
        )
        return result == 1
    except (CircuitBreakerOpenError, Exception):
        # Si Redis no está disponible, permitir el token (fallback seguro)
        return False

def verify_token(token: str) -> Optional[dict]:
    """Verifica y decodifica un token JWT"""
    # Verificar si el token está en blacklist
    if is_token_blacklisted(token):
        return None
    
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        return payload
    except JWTError:
        return None

def generate_csrf_token() -> str:
    """Genera un token CSRF aleatorio"""
    return str(uuid.uuid4())

def store_csrf_token(token: str, user_id: str) -> None:
    """Almacena token CSRF en Redis con expiración corta (1 hora) y circuit breaker"""
    if not get_redis_client():
        logger.error("Redis no disponible para CSRF", ErrorCodes.REDIS_CONNECTION_ERROR)
        raise Exception("Servicio de seguridad temporalmente no disponible")
    
    expire_seconds = 3600  # 1 hora
    try:
        redis_circuit_breaker.call(
            lambda: redis_client.setex(f"csrf:{user_id}:{token}", expire_seconds, "1")
        )
    except CircuitBreakerOpenError:
        logger.error("Circuit breaker Redis abierto para CSRF", ErrorCodes.REDIS_CONNECTION_ERROR)
        raise Exception("Servicio temporalmente no disponible")
    except Exception as e:
        logger.error(
            "Error al almacenar CSRF token",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e
        )
        raise

def verify_csrf_token(token: str, user_id: str, cookie_token: Optional[str] = None) -> bool:
    """
    Verifica que un token CSRF sea válido para un usuario con circuit breaker.
    Si se proporciona cookie_token, también verifica que coincida con el token del header.
    Esto proporciona doble verificación: el token debe estar en Redis Y coincidir con la cookie.
    """
    if not token or not user_id:
        return False
    
    if not get_redis_client():
        # Si Redis no está disponible, fallar de forma segura (rechazar)
        logger.warning("Redis no disponible para verificar CSRF", ErrorCodes.REDIS_CONNECTION_ERROR)
        return False
    
    try:
        # Verificar que el token existe en Redis
        key = f"csrf:{user_id}:{token}"
        token_exists = redis_circuit_breaker.call(
            lambda: redis_client.exists(key)
        ) == 1
        
        if not token_exists:
            return False
        
        # Si se proporciona cookie_token, verificar que coincida con el token del header
        # Esto previene que un atacante use un token CSRF robado si no tiene acceso a la cookie
        if cookie_token is not None:
            return token == cookie_token
        
        return True
    except (CircuitBreakerOpenError, Exception) as e:
        # Si Redis no está disponible, rechazar por seguridad
        logger.warning(
            "Error al verificar CSRF token, rechazando por seguridad",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e if not isinstance(e, CircuitBreakerOpenError) else None
        )
        return False

def delete_csrf_token(token: str, user_id: str) -> None:
    """Elimina un token CSRF de Redis con circuit breaker"""
    if not get_redis_client():
        return
    
    try:
        key = f"csrf:{user_id}:{token}"
        redis_circuit_breaker.call(
            lambda: redis_client.delete(key)
        )
    except (CircuitBreakerOpenError, Exception) as e:
        # No fallar si Redis no está disponible, solo loguear
        logger.warning(
            "Error al eliminar CSRF token (no crítico)",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e if not isinstance(e, CircuitBreakerOpenError) else None
        )

def anonymize_email(email: str) -> str:
    """Anonimiza email para logs - muestra solo primeros 2 caracteres del local y dominio completo"""
    if not email:
        return "unknown"
    try:
        parts = email.split('@')
        if len(parts) != 2:
            return "invalid"
        local, domain = parts
        # Mostrar solo primeros 2 caracteres del local y dominio completo
        if len(local) <= 2:
            return f"{local}***@{domain}"
        return f"{local[:2]}***@{domain}"
    except Exception:
        return "error"

def generate_setup_token() -> str:
    """Genera un token único para la inicialización del sistema"""
    return str(uuid.uuid4())

def store_setup_token(token: str) -> None:
    """Almacena el token de inicialización en Redis (expira en 24 horas) con circuit breaker"""
    if not get_redis_client():
        logger.error("Redis no disponible para setup token", ErrorCodes.REDIS_CONNECTION_ERROR)
        raise Exception("Servicio de inicialización temporalmente no disponible")
    
    expire_seconds = 24 * 60 * 60  # 24 horas
    try:
        redis_circuit_breaker.call(
            lambda: redis_client.setex("setup_token", expire_seconds, token)
        )
    except CircuitBreakerOpenError:
        logger.error("Circuit breaker Redis abierto para setup token", ErrorCodes.REDIS_CONNECTION_ERROR)
        raise Exception("Servicio temporalmente no disponible")
    except Exception as e:
        logger.error(
            "Error al almacenar setup token",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e
        )
        raise

def verify_setup_token(token: str) -> bool:
    """Verifica que el token de inicialización sea válido con circuit breaker"""
    if not token:
        return False
    
    if not get_redis_client():
        logger.warning("Redis no disponible para verificar setup token", ErrorCodes.REDIS_CONNECTION_ERROR)
        return False
    
    try:
        stored_token = redis_circuit_breaker.call(
            lambda: redis_client.get("setup_token")
        )
        return stored_token == token
    except (CircuitBreakerOpenError, Exception) as e:
        logger.warning(
            "Error al verificar setup token",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e if not isinstance(e, CircuitBreakerOpenError) else None
        )
        return False

def get_setup_token() -> Optional[str]:
    """Obtiene el token de inicialización actual con circuit breaker"""
    if not get_redis_client():
        return None
    
    try:
        return redis_circuit_breaker.call(
            lambda: redis_client.get("setup_token")
        )
    except (CircuitBreakerOpenError, Exception) as e:
        logger.warning(
            "Error al obtener setup token",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e if not isinstance(e, CircuitBreakerOpenError) else None
        )
        return None


# -------------------------------------------------------------------------
# Token de recuperación de contraseña (olvidé mi contraseña)
# -------------------------------------------------------------------------

def generate_password_reset_token() -> str:
    """Genera un token único para el enlace de recuperación de contraseña"""
    return str(uuid.uuid4())


def store_password_reset_token(token: str, user_id: str, ttl_seconds: int) -> None:
    """Almacena el token de reseteo en Redis con TTL."""
    if not get_redis_client():
        logger.error("Redis no disponible para token de reseteo", ErrorCodes.REDIS_CONNECTION_ERROR)
        raise Exception("Servicio temporalmente no disponible")
    key = f"password_reset:{token}"
    try:
        redis_circuit_breaker.call(
            lambda: redis_client.setex(key, ttl_seconds, user_id)
        )
    except CircuitBreakerOpenError:
        logger.error("Circuit breaker Redis abierto para password reset", ErrorCodes.REDIS_CONNECTION_ERROR)
        raise Exception("Servicio temporalmente no disponible")
    except Exception as e:
        logger.error(
            "Error al almacenar token de reseteo",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e
        )
        raise


def get_password_reset_user(token: str) -> Optional[str]:
    """Obtiene el user_id asociado a un token de reseteo. None si no existe o expiró."""
    if not get_redis_client() or not token:
        return None
    key = f"password_reset:{token}"
    try:
        return redis_circuit_breaker.call(
            lambda: redis_client.get(key)
        )
    except (CircuitBreakerOpenError, Exception) as e:
        logger.warning(
            "Error al obtener token de reseteo",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e if not isinstance(e, CircuitBreakerOpenError) else None
        )
        return None


def delete_password_reset_token(token: str) -> None:
    """Elimina el token de reseteo de Redis (tras uso correcto)."""
    if not get_redis_client() or not token:
        return
    key = f"password_reset:{token}"
    try:
        redis_circuit_breaker.call(lambda: redis_client.delete(key))
    except (CircuitBreakerOpenError, Exception) as e:
        logger.warning(
            "Error al eliminar token de reseteo",
            ErrorCodes.REDIS_OPERATION_ERROR,
            exc_info=e if not isinstance(e, CircuitBreakerOpenError) else None
        )


def generate_oauth_state() -> str:
    return str(uuid.uuid4())


def store_oauth_state(state: str, provider: str) -> None:
    key = f"oauth_state:{provider}:{state}"
    if get_redis_client():
        try:
            redis_circuit_breaker.call(
                lambda: redis_client.setex(key, OAUTH_STATE_TTL_SECONDS, "1")
            )
            return
        except CircuitBreakerOpenError:
            logger.error("Circuit breaker Redis abierto para estados OAuth", ErrorCodes.REDIS_CONNECTION_ERROR)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de autenticación temporalmente no disponible",
            )
        except Exception as e:
            logger.error(
                "Error al almacenar estado OAuth",
                ErrorCodes.REDIS_OPERATION_ERROR,
                exc_info=e,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No se pudo iniciar sesión con Microsoft",
            )
    if _oauth_state_memory_fallback_enabled():
        _oauth_memory_store(key)
        return
    logger.error("Redis no disponible para guardar estados OAuth", ErrorCodes.REDIS_CONNECTION_ERROR)
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Sesión temporal no disponible: Redis sin conexión.",
    )


def consume_oauth_state(state: str, provider: str) -> bool:
    if not state or not provider:
        return False
    key = f"oauth_state:{provider}:{state}"
    if get_redis_client():
        try:
            exists = redis_circuit_breaker.call(lambda: redis_client.exists(key)) == 1
            if exists:
                redis_circuit_breaker.call(lambda: redis_client.delete(key))
            return exists
        except (CircuitBreakerOpenError, Exception) as e:
            logger.warning(
                "Error al verificar estado OAuth",
                ErrorCodes.REDIS_OPERATION_ERROR,
                exc_info=e if not isinstance(e, CircuitBreakerOpenError) else None,
            )
            return False
    if _oauth_state_memory_fallback_enabled():
        return _oauth_memory_consume(key)
    return False


def sanitize_text(text: str, max_length: Optional[int] = None) -> str:
    """
    Sanitiza texto eliminando caracteres peligrosos y limitando longitud.
    No elimina HTML completo, solo caracteres que podrían ser problemáticos.
    Para sanitización completa de HTML, usar una librería como bleach.
    """
    if not text:
        return text
    
    # Eliminar caracteres de control excepto tab, newline, carriage return
    import re
    text = re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F\x7F]', '', text)
    
    # Limitar longitud si se especifica
    if max_length:
        text = text[:max_length]
    
    return text.strip()

