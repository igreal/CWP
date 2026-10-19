"""CWP 5.0 · consola del superadmin: paquetes .cwpkg, licencias, catálogo MCP y cuotas 24/7.

Montado en /api/superadmin:
- GET  /paquetes                              catálogo de versiones subidas
- POST /paquetes                              subir un .cwpkg (multipart «fichero»)
- POST /paquetes/{id}/vista-previa            qué se creará / actualizará / conservará
- POST /paquetes/{id}/instalar                instalar o actualizar (crea la empresa si no existe)
- GET  /paquetes/instalaciones                historial (filtro ?empresa=slug)
- POST /paquetes/instalaciones/{id}/revertir  deshacer una instalación
- GET/PUT /paquetes/licencias                 licencias por empresa (preparado para la tienda 5.x)
- GET  /mcp-catalogo                          catálogo común de conectores MCP
- GET/PUT /tenants/{id}/cuotas                cuotas del runtime 24/7 de la empresa
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import require_platform_operator, require_platform_operator_with_csrf
from app.core.tenancy import system_scope
from app.models.package import McpCatalogEntry
from app.models.tenant import Tenant
from app.services.cwpkg import service as P
from app.services.cwpkg.archive import PackageError

router = APIRouter()


def _bad(exc: Exception, code: int = 400) -> HTTPException:
    return HTTPException(status_code=code, detail=str(exc))


@router.get("/paquetes")
def list_packages(db: Session = Depends(get_db), user=Depends(require_platform_operator)):
    return P.list_releases(db)


@router.post("/paquetes", status_code=201)
async def upload_package(fichero: UploadFile = File(...), db: Session = Depends(get_db),
                         user=Depends(require_platform_operator_with_csrf)):
    limit = settings.CWP_PACKAGE_MAX_MB * 1024 * 1024
    data = await fichero.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"El paquete supera {settings.CWP_PACKAGE_MAX_MB} MB")
    if not data:
        raise HTTPException(status_code=400, detail="Fichero vacío")
    try:
        r, warnings, created = P.upload_release(db, data, user_id=str(user.id), filename=fichero.filename)
        db.commit()
    except PackageError as exc:
        db.rollback()
        raise _bad(exc) from exc
    return {"paquete": P.release_out(r), "avisos": warnings, "nuevo": created}


class PreviewIn(BaseModel):
    empresa: Optional[str] = Field(default=None, description="slug de la empresa de destino (por defecto, la del paquete)")
    sobrescribir: bool = False
    responsable_email: Optional[str] = None


@router.post("/paquetes/{release_id}/vista-previa")
def preview_package(release_id: str, data: PreviewIn, db: Session = Depends(get_db),
                    user=Depends(require_platform_operator_with_csrf)):
    try:
        return P.preview(db, release_id, tenant_slug=data.empresa, overwrite=data.sobrescribir,
                         owner_email=data.responsable_email)
    except PackageError as exc:
        raise _bad(exc) from exc


class InstallIn(PreviewIn):
    responsable_password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    agentes_activos: Optional[bool] = None
    confirmar: bool = Field(default=False, description="Debe ser true: se instala tras revisar la vista previa")


@router.post("/paquetes/{release_id}/instalar")
def install_package(release_id: str, data: InstallIn, db: Session = Depends(get_db),
                    user=Depends(require_platform_operator_with_csrf)):
    if not data.confirmar:
        raise HTTPException(status_code=400, detail="Revisa la vista previa y confirma la instalación")
    pwd_hash = None
    if data.responsable_password:
        from app.core.password_validator import validate_password_strength
        from app.core.security import get_password_hash

        ok, errors = validate_password_strength(data.responsable_password)
        if not ok:
            raise HTTPException(status_code=400, detail="; ".join(errors))
        pwd_hash = get_password_hash(data.responsable_password)
    try:
        return P.install(db, release_id, tenant_slug=data.empresa, overwrite=data.sobrescribir,
                         owner_email=(data.responsable_email or "").strip().lower() or None,
                         owner_password_hash=pwd_hash, agents_active=data.agentes_activos,
                         user_id=str(user.id), installer_email=user.email)
    except (PackageError, ValueError) as exc:
        raise _bad(exc) from exc


@router.get("/paquetes/instalaciones")
def list_installs(empresa: Optional[str] = None, db: Session = Depends(get_db),
                  user=Depends(require_platform_operator)):
    return P.list_installs(db, empresa)


@router.post("/paquetes/instalaciones/{install_id}/revertir")
def rollback_install(install_id: str, db: Session = Depends(get_db),
                     user=Depends(require_platform_operator_with_csrf)):
    try:
        return P.rollback(db, install_id)
    except PackageError as exc:
        raise _bad(exc) from exc


@router.get("/paquetes/licencias")
def list_licenses(empresa: Optional[str] = None, db: Session = Depends(get_db),
                  user=Depends(require_platform_operator)):
    return P.list_licenses(db, empresa)


class LicenseIn(BaseModel):
    empresa: str
    paquete: str
    estado: str = "activa"
    hasta: Optional[datetime] = None


@router.put("/paquetes/licencias")
def set_license(data: LicenseIn, db: Session = Depends(get_db), user=Depends(require_platform_operator_with_csrf)):
    try:
        P.set_license(db, data.empresa, data.paquete, data.estado, data.hasta)
    except PackageError as exc:
        raise _bad(exc) from exc
    return {"ok": True}


@router.get("/mcp-catalogo")
def mcp_catalog(db: Session = Depends(get_db), user=Depends(require_platform_operator)):
    with system_scope():
        rows = db.query(McpCatalogEntry).order_by(McpCatalogEntry.slug).all()
        return [{"slug": e.slug, "nombre": e.name, "dominio": e.domain,
                 "endpoint": f"{'https' if e.tls else 'http'}://{e.host}:{e.port}{e.path or ''}" if e.host else None,
                 "simulado": e.simulated, "credenciales": e.credential_provider, "tools": len(e.tools or []),
                 "origen": e.source_package} for e in rows]


# ─────────────────────────── cuotas del runtime 24/7 ───────────────────────────


@router.get("/tenants/{tenant_id}/cuotas")
def get_quotas(tenant_id: str, db: Session = Depends(get_db), user=Depends(require_platform_operator)):
    from app.services import runtime_quota as Q

    with system_scope():
        if db.get(Tenant, tenant_id) is None:
            raise HTTPException(status_code=404, detail="Empresa no encontrada")
    return Q.status(db, tenant_id)


class QuotaIn(BaseModel):
    max_concurrentes: Optional[int] = Field(default=None, ge=0, le=64)
    presupuesto_diario_cents: Optional[int] = Field(default=None, ge=0)
    pausada: Optional[bool] = None


@router.put("/tenants/{tenant_id}/cuotas")
def put_quotas(tenant_id: str, data: QuotaIn, db: Session = Depends(get_db),
               user=Depends(require_platform_operator_with_csrf)):
    from app.services import runtime_quota as Q

    try:
        Q.set_limits(db, tenant_id, max_concurrent=data.max_concurrentes,
                     daily_budget_cents=data.presupuesto_diario_cents, paused=data.pausada)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Q.status(db, tenant_id)
