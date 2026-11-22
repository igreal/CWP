"""CWP10 · F2: pantallas promovidas a «app del departamento» (MCP App o A2UI) con doble firma."""
from datetime import datetime
import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, String, Unicode, UnicodeText, UniqueConstraint

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import DepartmentScoped, TenantScoped

APP_DRAFT, APP_PENDING, APP_PUBLISHED, APP_REJECTED = "draft", "pending", "published", "rejected"


class DepartmentApp(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "department_apps"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(Unicode(120), nullable=False)
    description = Column(UnicodeText, nullable=True)
    kind = Column(String(16), nullable=False)  # mcp_app | a2ui
    spec = Column(PortableJSON, nullable=False, default=dict)
    status = Column(String(16), nullable=False, default=APP_DRAFT, index=True)
    created_by = Column(GUID(), ForeignKey("users.id"), nullable=False)
    approved_by = Column(GUID(), ForeignKey("users.id"), nullable=True)
    decided_at = Column(DateTime, nullable=True)
    decision_note = Column(UnicodeText, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class DepartmentAppPref(TenantScoped, Base):
    """Organización personal de cada usuario: favoritos y carpeta propia de las apps."""

    __tablename__ = "department_app_prefs"
    __table_args__ = (UniqueConstraint("app_id", "user_id", name="uq_department_app_pref"),)

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    app_id = Column(GUID(), ForeignKey("department_apps.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    favorite = Column(Boolean, default=False, nullable=False)
    folder = Column(Unicode(120), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
