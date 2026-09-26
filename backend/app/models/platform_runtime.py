"""Singleton de ajustes de motor editables desde Ajustes (sin tocar .env)."""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON

PLATFORM_RUNTIME_ROW_ID = "global"


class PlatformRuntimeSettings(Base):
    __tablename__ = "platform_runtime_settings"

    id = Column(String(16), primary_key=True)
    values = Column(PortableJSON, nullable=False, default=dict)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_by = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    updater = relationship("User", foreign_keys=[updated_by])
