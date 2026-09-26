"""Áreas de conocimiento: segmentación por prefijo de ruta del blob + grants.

Un área mapea un prefijo del contenedor de conocimiento (ej. `legal/`) a un
nombre de negocio. El acceso se concede por rol (personas) y por agente, con
nivel read o write; en chat el acceso efectivo es la intersección agente ∩ rol
(fail-closed), igual que los grants MCP. La ACL vive en SQL y no dentro de los
documentos: un .md nunca puede ampliar su propio alcance.
"""
from sqlalchemy import Column, DateTime, ForeignKey, String, Unicode, UnicodeText
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime

from app.core.database import Base
from app.core.db_types import GUID


class KnowledgeArea(Base):
    __tablename__ = "knowledge_areas"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug = Column(String(80), unique=True, nullable=False, index=True)
    name = Column(Unicode(200), nullable=False)
    # Prefijo de ruta en el contenedor de conocimiento; siempre con barra final.
    path_prefix = Column(String(200), unique=True, nullable=False)
    description = Column(UnicodeText, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    role_grants = relationship(
        "RoleKnowledgeGrant", back_populates="area", cascade="all, delete-orphan"
    )
    agent_grants = relationship(
        "AgentKnowledgeGrant", back_populates="area", cascade="all, delete-orphan"
    )


class RoleKnowledgeGrant(Base):
    """Acceso de un rol (personas) a un área de conocimiento: read o write."""

    __tablename__ = "role_knowledge_grants"

    role_id = Column(GUID(), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    area_id = Column(
        GUID(), ForeignKey("knowledge_areas.id", ondelete="CASCADE"), primary_key=True
    )
    access_level = Column(String(16), nullable=False, default="read")

    role = relationship("Role", back_populates="knowledge_grants")
    area = relationship("KnowledgeArea", back_populates="role_grants")


class AgentKnowledgeGrant(Base):
    """Acceso de un agente a un área de conocimiento: read o write.

    Write es lo que habilita agentes curadores que mantienen el knowledge.
    """

    __tablename__ = "agent_knowledge_grants"

    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), primary_key=True)
    area_id = Column(
        GUID(), ForeignKey("knowledge_areas.id", ondelete="CASCADE"), primary_key=True
    )
    access_level = Column(String(16), nullable=False, default="read")

    agent = relationship("Agent", back_populates="knowledge_grants")
    area = relationship("KnowledgeArea", back_populates="agent_grants")
