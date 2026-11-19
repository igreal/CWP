"""Agent Workspace (CWP10): artefactos compartidos usuario↔agente y acciones con confirmación.

- ``WorkspaceArtifact``: documento vivo de una conversación (markdown, html, hoja…).
  Cada cambio sube ``version`` y deja una ``WorkspaceArtifactVersion`` (historial completo).
  La escritura concurrente se resuelve con concurrencia optimista (``base_version``).
- ``WorkspaceAction``: escritura pedida desde una pantalla (MCP App) o por el agente en el
  chat. Nunca se ejecuta sin que el usuario la confirme; guarda riesgo, decisión y resultado.
"""
from datetime import datetime
import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UnicodeText
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import TenantScoped

ARTIFACT_KINDS = ("markdown", "html", "sheet", "document", "presentation")
OFFICE_KINDS = ("document", "sheet", "presentation")

ACTION_PENDING = "pending"
ACTION_EXECUTED = "executed"
ACTION_FAILED = "failed"
ACTION_REJECTED = "rejected"


class WorkspaceArtifact(TenantScoped, Base):
    __tablename__ = "workspace_artifacts"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(GUID(), ForeignKey("conversation_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(32), nullable=False, default="markdown")
    title = Column(String(200), nullable=False)
    content = Column(UnicodeText, nullable=False, default="")
    # Artefactos Office (document/sheet/presentation): binario vigente en ConversationFile.
    file_id = Column(GUID(), ForeignKey("conversation_files.id", ondelete="SET NULL"), nullable=True)
    version = Column(Integer, nullable=False, default=1)
    created_by = Column(String(120), nullable=False)
    updated_by = Column(String(120), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    versions = relationship(
        "WorkspaceArtifactVersion",
        back_populates="artifact",
        cascade="all, delete-orphan",
        order_by="WorkspaceArtifactVersion.version",
    )


class WorkspaceArtifactVersion(TenantScoped, Base):
    __tablename__ = "workspace_artifact_versions"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    artifact_id = Column(GUID(), ForeignKey("workspace_artifacts.id", ondelete="CASCADE"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    content = Column(UnicodeText, nullable=False, default="")
    file_id = Column(GUID(), ForeignKey("conversation_files.id", ondelete="SET NULL"), nullable=True)
    author = Column(String(120), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    artifact = relationship("WorkspaceArtifact", back_populates="versions")


class WorkspaceAction(TenantScoped, Base):
    __tablename__ = "workspace_actions"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(GUID(), ForeignKey("conversation_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=False, index=True)
    origin = Column(String(16), nullable=False, default="ui")  # ui | agent
    server_slug = Column(String(80), nullable=False)
    tool_name = Column(String(120), nullable=False)
    arguments = Column(PortableJSON, nullable=False, default=dict)
    governance = Column(String(32), nullable=False)
    risk_level = Column(String(16), nullable=False)
    risk_reasons = Column(PortableJSON, nullable=False, default=list)
    status = Column(String(16), nullable=False, default=ACTION_PENDING, index=True)
    result = Column(PortableJSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    decided_at = Column(DateTime, nullable=True)
