from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional
from app.core.password_validator import validate_password_strength
from app.schemas.user import UserOut

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    locale: Optional[str] = "es"
    
    @validator('password')
    def validate_password(cls, v):
        is_valid, errors = validate_password_strength(v)
        if not is_valid:
            raise ValueError('; '.join(errors))
        return v

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    password_reset_required: bool = False

class LoginResponse(BaseModel):
    """Respuesta del login que incluye datos del usuario para evitar segunda petición"""
    token_type: str = "bearer"
    password_reset_required: bool = False
    user: Optional[UserOut] = None  # Datos del usuario (opcional para compatibilidad)

class RefreshTokenRequest(BaseModel):
    refresh_token: Optional[str] = None

class LogoutRequest(BaseModel):
    refresh_token: str


class RecuperarPasswordRequest(BaseModel):
    """Solicitud de enlace para recuperar contraseña (olvidé mi contraseña)."""
    email: EmailStr


class MagicLinkRequest(BaseModel):
    """Solicitud de enlace mágico de acceso (sin contraseña)."""
    email: EmailStr


class RestablecerPasswordRequest(BaseModel):
    """Solicitud para restablecer contraseña con token del enlace de email."""
    token: str
    new_password: str = Field(..., min_length=8)

    @validator('new_password')
    def validate_password(cls, v):
        is_valid, errors = validate_password_strength(v)
        if not is_valid:
            raise ValueError('; '.join(errors))
        return v

