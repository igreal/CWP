"""
Sistema de logging estructurado y seguro para la aplicaci?n.
Sanitiza informaci?n sensible y proporciona c?digos de error para referencias internas.
"""
import logging
import sys
import json
import os
from typing import Any, Dict, Optional
from datetime import datetime, timezone
from app.core.config import settings


class SecureFormatter(logging.Formatter):
    """Formatter que sanitiza informaci?n sensible en logs"""
    
    # Patrones que pueden contener informaci?n sensible
    SENSITIVE_PATTERNS = [
        'password', 'token', 'secret', 'key', 'authorization',
        'cookie', 'session', 'credential', 'api_key', 'jwt'
    ]
    
    def format(self, record: logging.LogRecord) -> str:
        """Formatea el log sanitizando informaci?n sensible"""
        # Crear copia del record para no modificar el original
        record_copy = logging.makeLogRecord(record.__dict__)
        
        # Sanitizar mensaje
        if hasattr(record_copy, 'msg') and record_copy.msg:
            record_copy.msg = self._sanitize_message(str(record_copy.msg))
        
        # Sanitizar argumentos
        if hasattr(record_copy, 'args') and record_copy.args:
            if isinstance(record_copy.args, tuple):
                record_copy.args = tuple(
                    self._sanitize_message(str(arg)) if isinstance(arg, str) else arg
                    for arg in record_copy.args
                )
        
        # Sanitizar exc_info si existe
        if hasattr(record_copy, 'exc_info') and record_copy.exc_info:
            exc_type, exc_value, exc_traceback = record_copy.exc_info
            if exc_value:
                exc_value_str = str(exc_value)
                sanitized_exc = self._sanitize_message(exc_value_str)
                # No intentar recrear excepciones HTTPException u otras excepciones complejas
                # Solo sanitizar el mensaje si es posible
                try:
                    # Si es una excepci?n simple, intentar recrearla
                    if isinstance(exc_value, (ValueError, TypeError, AttributeError)):
                        record_copy.exc_info = (exc_type, type(exc_value)(sanitized_exc), exc_traceback)
                    else:
                        # Para otras excepciones, mantener la original pero con mensaje sanitizado en el log
                        record_copy.exc_info = (exc_type, exc_value, exc_traceback)
                except Exception:
                    # Si falla, mantener la excepci?n original
                    record_copy.exc_info = (exc_type, exc_value, exc_traceback)
        
        return super().format(record_copy)
    
    def _sanitize_message(self, message: str) -> str:
        """Sanitiza un mensaje eliminando informaci?n sensible"""
        if not message:
            return message
        
        message_lower = message.lower()
        
        # Verificar si el mensaje contiene patrones sensibles
        for pattern in self.SENSITIVE_PATTERNS:
            if pattern in message_lower:
                # Reemplazar valores que parecen ser sensibles
                # Esto es una aproximaci?n - en producci?n se podr?a usar regex m?s sofisticado
                words = message.split()
                sanitized_words = []
                for word in words:
                    word_lower = word.lower()
                    # Si la palabra contiene el patr?n y parece ser un valor (no solo el nombre del campo)
                    if pattern in word_lower and '=' in word:
                        # Intentar extraer y sanitizar el valor
                        if '=' in word:
                            parts = word.split('=', 1)
                            if len(parts) == 2:
                                sanitized_words.append(f"{parts[0]}=[REDACTED]")
                            else:
                                sanitized_words.append(word)
                        else:
                            sanitized_words.append(word)
                    else:
                        sanitized_words.append(word)
                message = ' '.join(sanitized_words)
        
        return message


class StructuredLogger:
    """Logger estructurado que genera logs en formato JSON para producci?n"""
    
    def __init__(self, name: str):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO if settings.ENVIRONMENT == "production" else logging.DEBUG)
        
        # Evitar duplicar handlers
        if not self.logger.handlers:
            handler = logging.StreamHandler(sys.stdout)
            
            if settings.ENVIRONMENT == "production":
                # En producci?n, usar formato JSON estructurado
                handler.setFormatter(logging.Formatter(
                    '{"timestamp": "%(asctime)s", "level": "%(levelname)s", '
                    '"logger": "%(name)s", "message": "%(message)s", '
                    '"module": "%(module)s", "function": "%(funcName)s", "line": %(lineno)d}'
                ))
            else:
                # En desarrollo, usar formato legible con sanitizaci?n
                handler.setFormatter(SecureFormatter(
                    '%(asctime)s - %(name)s - %(levelname)s - %(message)s [%(module)s:%(funcName)s:%(lineno)d]'
                ))
            
            self.logger.addHandler(handler)
    
    def _log_with_code(self, level: str, message: str, error_code: Optional[str] = None,
                      extra_data: Optional[Dict[str, Any]] = None, exc_info: Optional[Exception] = None):
        """Log con c?digo de error y datos adicionales"""
        log_data = {
            'message': message,
            'error_code': error_code,
            **(extra_data or {})
        }
        
        # En producci?n, solo loguear c?digo de error, no detalles t?cnicos
        if settings.ENVIRONMENT == "production" and error_code:
            log_message = f"[{error_code}] {message}"
        else:
            # En desarrollo, incluir m?s detalles
            if extra_data:
                log_message = f"{message} | Data: {json.dumps(extra_data, default=str)}"
            else:
                log_message = message
        
        log_method = getattr(self.logger, level.lower())
        
        if exc_info:
            log_method(log_message, exc_info=exc_info)
        else:
            log_method(log_message)
    
    def info(self, message: str, error_code: Optional[str] = None, extra_data: Optional[Dict[str, Any]] = None):
        """Log de informaci?n"""
        self._log_with_code('info', message, error_code, extra_data)
    
    def warning(
        self,
        message: str,
        error_code: Optional[str] = None,
        extra_data: Optional[Dict[str, Any]] = None,
        exc_info: Optional[Exception] = None,
    ):
        """Log de advertencia"""
        self._log_with_code('warning', message, error_code, extra_data, exc_info)
    
    def error(self, message: str, error_code: Optional[str] = None, 
             extra_data: Optional[Dict[str, Any]] = None, exc_info: Optional[Exception] = None):
        """Log de error con sanitizaci?n"""
        # Sanitizar el mensaje antes de loguear
        sanitized_message = self._sanitize_error_message(message, exc_info)
        self._log_with_code('error', sanitized_message, error_code, extra_data, exc_info)
    
    def critical(self, message: str, error_code: Optional[str] = None, 
                extra_data: Optional[Dict[str, Any]] = None, exc_info: Optional[Exception] = None):
        """Log cr?tico"""
        sanitized_message = self._sanitize_error_message(message, exc_info)
        self._log_with_code('critical', sanitized_message, error_code, extra_data, exc_info)
    
    def debug(self, message: str, error_code: Optional[str] = None, extra_data: Optional[Dict[str, Any]] = None):
        """Log de debug (solo en desarrollo)"""
        if settings.ENVIRONMENT != "production":
            self._log_with_code('debug', message, error_code, extra_data)
    
    def _sanitize_error_message(self, message: str, exc_info: Optional[Exception] = None) -> str:
        """Sanitiza mensajes de error eliminando informaci?n sensible"""
        if not message:
            return "Error sin mensaje"
        
        # Lista de patrones que pueden contener informaci?n sensible
        sensitive_patterns = [
            'password', 'token', 'secret', 'key', 'authorization',
            'database', 'connection string', 'sql', 'query',
            'file path', 'directory', 'stack trace'
        ]
        
        message_lower = message.lower()
        
        # Si el mensaje contiene informaci?n sensible, reemplazarla
        for pattern in sensitive_patterns:
            if pattern in message_lower:
                # En producci?n, solo mostrar que hubo un error, no los detalles
                if settings.ENVIRONMENT == "production":
                    return f"Error interno del servidor (verificar logs del sistema para c?digo de error)"
        
        return message
    
    def log_security_event(self, event_type: str, details: Dict[str, Any], severity: str = "info"):
        """Log de eventos de seguridad (exportados a Application Insights vía OpenTelemetry si está activo)."""
        sanitized_details = {}
        for key, value in details.items():
            if any(sensitive in key.lower() for sensitive in ['password', 'token', 'secret', 'key']):
                sanitized_details[key] = "[REDACTED]"
            elif isinstance(value, str) and len(value) > 100:
                sanitized_details[key] = value[:100] + "..."
            else:
                sanitized_details[key] = value

        log_message = f"Security Event: {event_type}"
        error_code = f"SEC_{event_type.upper()}"
        payload = {
            "event_type": event_type,
            "severity": severity,
            **sanitized_details,
        }
        self._log_with_code(severity, log_message, error_code, payload)


def get_logger(name: str) -> StructuredLogger:
    """Obtiene un logger estructurado para un m?dulo"""
    return StructuredLogger(name)


# C?digos de error est?ndar para referencias internas
class ErrorCodes:
    """C?digos de error para referencias internas sin exponer detalles"""
    
    # Autenticaci?n
    AUTH_LOGIN_FAILED = "AUTH_001"
    AUTH_RATE_LIMIT_EXCEEDED = "AUTH_002"
    AUTH_TOKEN_INVALID = "AUTH_003"
    AUTH_TOKEN_EXPIRED = "AUTH_004"
    AUTH_CSRF_INVALID = "AUTH_005"
    
    # Rate Limiting
    RATE_LIMIT_REDIS_ERROR = "RATE_001"
    RATE_LIMIT_GLOBAL_EXCEEDED = "RATE_002"
    
    # Base de Datos
    DB_CONNECTION_ERROR = "DB_001"
    DB_QUERY_ERROR = "DB_002"
    DB_TIMEOUT = "DB_003"
    
    # Redis
    REDIS_CONNECTION_ERROR = "REDIS_001"
    REDIS_OPERATION_ERROR = "REDIS_002"
    
    # Validaci?n
    VALIDATION_INPUT_INVALID = "VAL_001"
    VALIDATION_INPUT_TOO_LONG = "VAL_002"
    
    # General
    INTERNAL_ERROR = "GEN_001"
    SERVICE_UNAVAILABLE = "GEN_002"
    CONFIGURATION_ERROR = "GEN_003"
    VALIDATION_ERROR = "VAL_003"
    
    # Chat / motor conversacional
    CHAT_ENGINE_ERROR = "CHAT_001"
    CHAT_MCP_ERROR = "CHAT_002"
    CHAT_LLM_ERROR = "CHAT_003"
    CHAT_LLM_TIMEOUT = "CHAT_004"

    # Storage
    STORAGE_ERROR = "STOR_001"
    STORAGE_UPLOAD_ERROR = "STOR_002"
    STORAGE_DELETE_ERROR = "STOR_003"

