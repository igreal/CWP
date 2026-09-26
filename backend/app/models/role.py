from sqlalchemy import Column, String, Boolean, DateTime, Text
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
from app.core.database import Base
from app.core.db_types import GUID

class Role(Base):
    __tablename__ = "roles"  # Mantener nombre original para compatibilidad
    
    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    is_system = Column(Boolean, default=False, nullable=False)  # Roles del sistema no se pueden eliminar
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relaciones
    users = relationship("User", back_populates="role")
    permissions = relationship(
        "Permission",
        secondary="role_permissions",
        back_populates="roles",
        lazy="joined",
    )
    mcp_grants = relationship("RoleMcpGrant", back_populates="role", cascade="all, delete-orphan")
    mcp_tool_grants = relationship("RoleMcpToolGrant", back_populates="role", cascade="all, delete-orphan")
    knowledge_grants = relationship(
        "RoleKnowledgeGrant", back_populates="role", cascade="all, delete-orphan"
    )

