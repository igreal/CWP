from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional
from datetime import datetime
from uuid import UUID
import base64
from app.core.password_validator import validate_password_strength

class UserBase(BaseModel):
    email: EmailStr
    first_name: Optional[str] = Field(None, max_length=120)
    last_name: Optional[str] = Field(None, max_length=120)
    locale: Optional[str] = Field("es", max_length=10)

class UserCreate(UserBase):
    password: str = Field(..., min_length=8)
    
    @validator('password')
    def validate_password(cls, v):
        is_valid, errors = validate_password_strength(v)
        if not is_valid:
            raise ValueError('; '.join(errors))
        return v

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    first_name: Optional[str] = Field(None, max_length=120)
    last_name: Optional[str] = Field(None, max_length=120)
    locale: Optional[str] = Field(None, max_length=10)
    avatar_url: Optional[str] = None
    bio: Optional[str] = Field(None, max_length=500)
    background_image: Optional[str] = Field(None, max_length=50)
    
    @validator('avatar_url')
    def validate_avatar_size(cls, v):
        """Valida el tamaño de avatar_url si es una imagen base64"""
        if v is None:
            return v
        
        # Si es una URL normal, permitir (validación básica)
        if v.startswith('http://') or v.startswith('https://'):
            if len(v) > 2048:  # Límite razonable para URLs
                raise ValueError('La URL del avatar es demasiado larga (máximo 2048 caracteres)')
            return v
        
        # Si es base64, validar tamaño
        if v.startswith('data:image'):
            try:
                # Separar header y datos
                if ',' not in v:
                    raise ValueError('Formato de imagen base64 inválido')
                
                header, encoded = v.split(',', 1)
                
                # Validar formato de imagen
                valid_formats = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp']
                if not any(fmt in header for fmt in valid_formats):
                    raise ValueError('Formato de imagen no soportado. Use JPEG, PNG, GIF o WebP')
                
                # Decodificar y validar tamaño
                try:
                    decoded = base64.b64decode(encoded, validate=True)
                    max_size = 500 * 1024  # 500KB
                    if len(decoded) > max_size:
                        raise ValueError(f'La imagen es demasiado grande (máximo {max_size // 1024}KB, actual: {len(decoded) // 1024}KB)')
                except Exception as e:
                    if 'too large' in str(e).lower():
                        raise
                    raise ValueError('Formato de imagen base64 inválido o corrupto')
                
            except ValueError:
                raise
            except Exception as e:
                raise ValueError(f'Error al validar imagen: {str(e)}')
        
        return v

class UserAdminCreate(UserBase):
    # Sin contraseña → el usuario entra por magic link (se le envía invitación).
    password: Optional[str] = Field(None, min_length=8)
    role_id: str
    avatar_url: Optional[str] = None
    background_image: Optional[str] = None

    @validator('password')
    def validate_password(cls, v):
        if v in (None, ''):
            return None
        is_valid, errors = validate_password_strength(v)
        if not is_valid:
            raise ValueError('; '.join(errors))
        return v

class UserAdminUpdate(BaseModel):
    email: Optional[EmailStr] = None
    first_name: Optional[str] = Field(None, max_length=120)
    last_name: Optional[str] = Field(None, max_length=120)
    role_id: Optional[str] = None
    is_active: Optional[bool] = None
    locale: Optional[str] = Field(None, max_length=10)
    avatar_url: Optional[str] = None
    bio: Optional[str] = Field(None, max_length=500)
    background_image: Optional[str] = Field(None, max_length=50)
    manager_id: Optional[str] = None  # CWP10 G17: responsable del equipo (key user)
    
    @validator('avatar_url')
    def validate_avatar_size(cls, v):
        """Valida el tamaño de avatar_url si es una imagen base64"""
        if v is None:
            return v
        
        # Si es una URL normal, permitir (validación básica)
        if v.startswith('http://') or v.startswith('https://'):
            if len(v) > 2048:  # Límite razonable para URLs
                raise ValueError('La URL del avatar es demasiado larga (máximo 2048 caracteres)')
            return v
        
        # Si es base64, validar tamaño
        if v.startswith('data:image'):
            try:
                # Separar header y datos
                if ',' not in v:
                    raise ValueError('Formato de imagen base64 inválido')
                
                header, encoded = v.split(',', 1)
                
                # Validar formato de imagen
                valid_formats = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp']
                if not any(fmt in header for fmt in valid_formats):
                    raise ValueError('Formato de imagen no soportado. Use JPEG, PNG, GIF o WebP')
                
                # Decodificar y validar tamaño
                try:
                    decoded = base64.b64decode(encoded, validate=True)
                    max_size = 500 * 1024  # 500KB
                    if len(decoded) > max_size:
                        raise ValueError(f'La imagen es demasiado grande (máximo {max_size // 1024}KB, actual: {len(decoded) // 1024}KB)')
                except Exception as e:
                    if 'too large' in str(e).lower():
                        raise
                    raise ValueError('Formato de imagen base64 inválido o corrupto')
                
            except ValueError:
                raise
            except Exception as e:
                raise ValueError(f'Error al validar imagen: {str(e)}')
        
        return v

class UserOut(BaseModel):
    id: str
    email: str
    first_name: Optional[str]
    last_name: Optional[str]
    display_name: str
    role_id: str
    role_name: Optional[str] = None
    is_superadmin: bool = False
    is_platform_admin: bool = False
    is_platform_operator: bool = False  # operador de la plataforma multiempresa (users.is_superadmin)
    permissions: list[str] = []
    is_active: bool
    is_verified: bool
    locale: Optional[str]
    avatar_url: Optional[str]
    bio: Optional[str]
    background_image: Optional[str]
    password_reset_required: bool
    created_at: datetime
    last_login_at: Optional[datetime]
    manager_id: Optional[str] = None
    
    class Config:
        from_attributes = True

class UserPasswordReset(BaseModel):
    new_password: str = Field(..., min_length=8)
    require_change_on_login: bool = False

    @validator('new_password')
    def validate_password(cls, v):
        is_valid, errors = validate_password_strength(v)
        if not is_valid:
            raise ValueError('; '.join(errors))
        return v

class UserChangePassword(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)
    
    @validator('new_password')
    def validate_password(cls, v):
        is_valid, errors = validate_password_strength(v)
        if not is_valid:
            raise ValueError('; '.join(errors))
        return v

class UserDeactivate(BaseModel):
    reason: Optional[str] = Field(None, max_length=500)

