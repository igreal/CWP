"""Chunks embebidos del conocimiento (búsqueda semántica con pgvector).

Cada .md de la base de conocimiento se trocea (``KNOWLEDGE_CHUNK_CHARS``) y se
embebe con Gemini; ``kb_path`` es la ruta lógica del documento dentro del
tenant («fuentes/…», «aprendizajes/…»). El aislamiento lo da ``tenant_id``
(TenantScoped); los agentes solo ven los chunks bajo los prefijos de las áreas
a las que tienen acceso — el filtro se aplica en la consulta, igual que la ACL
del grafo.
"""
from sqlalchemy import Column, DateTime, Index, Integer, String, UnicodeText
import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector

from app.core.config import settings
from app.core.database import Base
from app.core.db_types import GUID
from app.core.tenancy import TenantScoped


class KnowledgeChunk(TenantScoped, Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        Index("ix_knowledge_chunks_tenant_path", "tenant_id", "kb_path"),
    )

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    # Ruta lógica del .md en el almacén del tenant (sin prefijo físico t/<id>/).
    kb_path = Column(String(500), nullable=False)
    chunk_idx = Column(Integer, nullable=False)
    # Encabezado markdown más próximo hacia arriba (contexto del trozo).
    heading = Column(UnicodeText, nullable=True)
    texto = Column(UnicodeText, nullable=False)
    # sha256 del documento .md indexado: detecta contenido cambiado.
    sha = Column(String(64), nullable=False)
    embedding = Column(Vector(settings.EMBEDDING_DIMS), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
