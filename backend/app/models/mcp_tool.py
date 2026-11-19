from sqlalchemy import Column, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime

from app.core.database import Base
from app.core.tenancy import TenantScoped
from app.core.db_types import GUID, PortableJSON


class McpTool(TenantScoped, Base):
    __tablename__ = "mcp_tools"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id = Column(GUID(), ForeignKey("mcp_servers.id"), nullable=False, index=True)
    slug = Column(String(80), nullable=False)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)
    input_schema = Column(PortableJSON, nullable=True)
    # Vacío = sin clasificar. Fail-closed: no se ofrece ni se ejecuta hasta
    # que alguien la marque como read / write / legacy.
    governance = Column(String(32), nullable=False, default="", server_default="")
    # MCP Apps: pantalla ``ui://`` que el servidor declara en ``_meta.ui.resourceUri``.
    ui_resource_uri = Column(String(300), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    server = relationship("McpServer", back_populates="tools")
