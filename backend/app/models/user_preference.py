"""Preferencias de UI por usuario (menú: favoritos, orden, colapsado)."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON


def _uid() -> str:
    return str(uuid.uuid4())


class UserPreference(Base):
    """Preferencias de interfaz del usuario — independientes de la empresa.

    nav_order: ids de entrada del menú en el orden elegido por el usuario.
    nav_favorites: ids marcados como favoritos (sección «Favoritos» arriba).
    sidebar_collapsed: último estado del menú lateral.
    """

    __tablename__ = "user_preferences"

    id = Column(GUID(), primary_key=True, default=_uid)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"),
                     unique=True, index=True, nullable=False)
    nav_order = Column(PortableJSON, nullable=False, default=list)
    nav_favorites = Column(PortableJSON, nullable=False, default=list)
    sidebar_collapsed = Column(PortableJSON, nullable=True)  # None = sin tocar
    extra = Column(PortableJSON, nullable=False, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow,
                        nullable=False)
