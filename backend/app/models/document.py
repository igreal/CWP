"""Gestor de documentos de la empresa (CWP 7.0 · «Mis documentos»).

Documentos que personas y agentes comparten. ``department_id NULL`` = general
(compartido entre departamentos); con departamento, solo lo ve ese departamento.
El binario vive en el almacén local bajo ``documentos/`` (mismo volumen cwp_files).
"""
from datetime import datetime
import uuid

from sqlalchemy import Column, DateTime, Integer, String, Unicode

from app.core.database import Base
from app.core.db_types import GUID
from app.core.tenancy import DepartmentShared, TenantScoped


class Document(DepartmentShared, TenantScoped, Base):
    __tablename__ = "documents"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    filename = Column(Unicode(300), nullable=False)
    content_type = Column(String(150), nullable=False, default="application/octet-stream")
    size_bytes = Column(Integer, nullable=False, default=0)
    sha256 = Column(String(64), nullable=False, default="")
    storage_ref = Column(String(400), nullable=False, default="")
    uploaded_by_kind = Column(String(10), nullable=False, default="persona")  # persona · agente
    uploaded_by_ref = Column(String(120), nullable=True)   # id de usuario o slug de agente
    uploaded_by_label = Column(Unicode(160), nullable=False, default="")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
