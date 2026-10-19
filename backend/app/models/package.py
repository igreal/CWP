"""CWP 5.0 · paquetes .cwpkg: catálogo de Cognition Workers, licencias e instalaciones.

- ``PackageRelease``: cada versión de un paquete subida por el superadmin (plataforma).
- ``PackageLicense``: qué paquetes ha comprado cada empresa (preparado para la tienda 5.x).
- ``PackageInstall``: cada instalación o actualización en una empresa, con su diario de
  cambios (para revertir) y las huellas de lo instalado (para detectar personalizaciones).
- ``McpCatalogEntry``: catálogo común de conectores MCP de la plataforma (lo único que
  comparten las empresas); cada empresa los instancia con sus propias credenciales.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Unicode, UnicodeText, UniqueConstraint

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON


def _uid() -> str:
    return str(uuid.uuid4())


class PackageRelease(Base):
    __tablename__ = "package_releases"
    __table_args__ = (UniqueConstraint("package_id", "version", name="uq_package_release_version"),)

    id = Column(GUID(), primary_key=True, default=_uid)
    package_id = Column(String(80), nullable=False, index=True)  # p. ej. «cw.gestoria»
    version = Column(String(40), nullable=False)
    name = Column(Unicode(200), nullable=False)
    kind = Column(String(20), nullable=False, default="company")  # company · addon
    vendor = Column(Unicode(120), nullable=True)
    description = Column(UnicodeText, nullable=True)
    sha256 = Column(String(64), nullable=False)
    signed = Column(Boolean, nullable=False, default=False)
    size_bytes = Column(Integer, nullable=False, default=0)
    storage_path = Column(String(400), nullable=False)
    manifest = Column(PortableJSON, nullable=False, default=dict)
    price_cents = Column(Integer, nullable=True)
    uploaded_by_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class PackageLicense(Base):
    __tablename__ = "package_licenses"
    __table_args__ = (UniqueConstraint("tenant_id", "package_id", name="uq_package_license"),)

    id = Column(GUID(), primary_key=True, default=_uid)
    tenant_id = Column(GUID(), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    package_id = Column(String(80), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="activa")  # activa · caducada · revocada
    source = Column(String(20), nullable=False, default="superadmin")  # superadmin · tienda
    valid_until = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class PackageInstall(Base):
    __tablename__ = "package_installs"

    id = Column(GUID(), primary_key=True, default=_uid)
    tenant_id = Column(GUID(), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    release_id = Column(GUID(), ForeignKey("package_releases.id", ondelete="SET NULL"), nullable=True)
    package_id = Column(String(80), nullable=False, index=True)
    version = Column(String(40), nullable=False)
    previous_version = Column(String(40), nullable=True)
    status = Column(String(20), nullable=False, default="aplicado")  # aplicado · revertido · fallido
    # {"<tipo>:<depto>:<clave>": {"pkg": hash_fuente, "db": hash_instalado}}
    fingerprints = Column(PortableJSON, nullable=False, default=dict)
    # Diario de cambios para revertir: [{"op": "insert"|"update", "table", "id", "before"}…]
    journal = Column(PortableJSON, nullable=False, default=list)
    files_journal = Column(PortableJSON, nullable=False, default=list)  # [{"path", "before_b64"|None}]
    summary = Column(PortableJSON, nullable=False, default=dict)
    options = Column(PortableJSON, nullable=False, default=dict)
    installed_by_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    reverted_at = Column(DateTime, nullable=True)


class McpCatalogEntry(Base):
    __tablename__ = "mcp_catalog"

    id = Column(GUID(), primary_key=True, default=_uid)
    slug = Column(String(80), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    domain = Column(String(200), nullable=True)
    host = Column(String(200), nullable=True)
    port = Column(Integer, nullable=True)
    path = Column(String(200), nullable=True)
    tls = Column(Boolean, nullable=False, default=False)
    simulated = Column(Boolean, nullable=False, default=False)
    # Credenciales que debe aportar cada empresa (p. ej. ["google"]): proveedor de TenantIntegration
    credential_provider = Column(String(40), nullable=True)
    tools = Column(PortableJSON, nullable=False, default=list)  # [{"slug","name","description","governance"}]
    description = Column(UnicodeText, nullable=True)
    source_package = Column(String(80), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
