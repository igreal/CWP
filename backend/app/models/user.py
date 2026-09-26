from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, String, Text, Unicode, UnicodeText, text
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
from app.core.database import Base
from app.core.db_types import GUID

class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index(
            "uq_users_oauth_provider_id",
            "oauth_provider_id",
            unique=True,
            mssql_where=text("oauth_provider_id IS NOT NULL"),
            postgresql_where=text("oauth_provider_id IS NOT NULL"),
        ),
    )
    
    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    first_name = Column(Unicode(120), nullable=True)
    last_name = Column(Unicode(120), nullable=True)
    role_id = Column(GUID(), ForeignKey("roles.id"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    phone_number = Column(String(50), nullable=True)
    push_token = Column(Text, nullable=True)
    locale = Column(String(10), default="es", nullable=True)
    avatar_url = Column(UnicodeText, nullable=True)
    bio = Column(UnicodeText, nullable=True)
    background_image = Column(String(50), default="1", nullable=True)  # 1, 2, o 3
    password_reset_required = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_login_at = Column(DateTime, nullable=True)
    auth_provider = Column(String(50), default="local", nullable=False)
    oauth_provider_id = Column(String(255), nullable=True)
    disabled_at = Column(DateTime, nullable=True)
    disabled_reason = Column(UnicodeText, nullable=True)
    disabled_by = Column(GUID(), ForeignKey("users.id"), nullable=True)
    
    is_superadmin = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relaciones
    role = relationship("Role", back_populates="users")
    disabled_by_user = relationship("User", remote_side=[id])
    
    @property
    def display_name(self) -> str:
        """Retorna el nombre completo o email"""
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        elif self.first_name:
            return self.first_name
        return self.email

