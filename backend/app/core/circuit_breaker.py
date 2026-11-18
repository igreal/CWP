"""
Circuit Breaker para proteger contra fallos en dependencias externas (Redis, DB).
Implementa el patrón Circuit Breaker para evitar cascadas de fallos.
"""
import time
from typing import Callable, Any, Optional
from enum import Enum
from app.core.logger import get_logger, ErrorCodes

logger = get_logger(__name__)


class CircuitState(Enum):
    """Estados del circuit breaker"""
    CLOSED = "closed"  # Funcionando normalmente
    OPEN = "open"  # Fallando, rechaza requests
    HALF_OPEN = "half_open"  # Probando si el servicio se recuperó


class CircuitBreaker:
    """
    Circuit Breaker para proteger contra fallos en servicios externos.
    
    Args:
        failure_threshold: Número de fallos antes de abrir el circuito
        recovery_timeout: Tiempo en segundos antes de intentar recuperación
        expected_exception: Excepción esperada que indica fallo del servicio
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: type = Exception,
        name: str = "circuit_breaker"
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.name = name
        
        self.failure_count = 0
        self.last_failure_time: Optional[float] = None
        self.state = CircuitState.CLOSED
        self.success_count = 0
        self.half_open_success_threshold = 2  # Necesita 2 éxitos para cerrar
    
    def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        Ejecuta una función con protección de circuit breaker.
        
        Returns:
            Resultado de la función si tiene éxito
            
        Raises:
            CircuitBreakerOpenError: Si el circuito está abierto
            Exception: Si la función falla y el circuito está cerrado
        """
        # Verificar estado del circuito
        if self.state == CircuitState.OPEN:
            # Verificar si ha pasado el tiempo de recuperación
            if self.last_failure_time and (time.time() - self.last_failure_time) >= self.recovery_timeout:
                logger.info(f"Circuit breaker {self.name} entrando en estado HALF_OPEN")
                self.state = CircuitState.HALF_OPEN
                self.success_count = 0
            else:
                # Circuito aún abierto, rechazar request
                logger.warning(
                    f"Circuit breaker {self.name} está OPEN, rechazando request",
                    ErrorCodes.SERVICE_UNAVAILABLE
                )
                raise CircuitBreakerOpenError(
                    f"Servicio {self.name} temporalmente no disponible. Intenta más tarde."
                )
        
        # Intentar ejecutar la función
        try:
            result = func(*args, **kwargs)
            
            # Si llegamos aquí, la función tuvo éxito
            self._on_success()
            return result
            
        except self.expected_exception as e:
            # Fallo esperado
            self._on_failure()
            raise
        except Exception as e:
            # Otro tipo de error - no contar como fallo del servicio
            # pero re-lanzar la excepción
            raise
    
    def _on_success(self):
        """Maneja un éxito en la llamada"""
        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.half_open_success_threshold:
                logger.info(f"Circuit breaker {self.name} cerrado después de recuperación exitosa")
                self.state = CircuitState.CLOSED
                self.failure_count = 0
                self.success_count = 0
        elif self.state == CircuitState.CLOSED:
            # Resetear contador de fallos en caso de éxito
            self.failure_count = 0
    
    def _on_failure(self):
        """Maneja un fallo en la llamada"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.state == CircuitState.HALF_OPEN:
            # Si falla en half-open, volver a abrir
            logger.warning(
                f"Circuit breaker {self.name} vuelve a abrirse después de fallo en HALF_OPEN",
                ErrorCodes.SERVICE_UNAVAILABLE
            )
            self.state = CircuitState.OPEN
            self.success_count = 0
        elif self.failure_count >= self.failure_threshold:
            # Abrir el circuito
            logger.error(
                f"Circuit breaker {self.name} abierto después de {self.failure_count} fallos",
                ErrorCodes.SERVICE_UNAVAILABLE
            )
            self.state = CircuitState.OPEN
    
    def reset(self):
        """Resetea el circuit breaker manualmente"""
        logger.info(f"Circuit breaker {self.name} reseteado manualmente")
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = None
    
    def get_state(self) -> CircuitState:
        """Obtiene el estado actual del circuit breaker"""
        return self.state


class CircuitBreakerOpenError(Exception):
    """Excepción lanzada cuando el circuit breaker está abierto"""
    pass


# Instancias globales de circuit breakers
redis_circuit_breaker = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=30,
    expected_exception=Exception,
    name="redis"
)

db_circuit_breaker = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=30,
    expected_exception=Exception,
    name="database"
)

