"""Paquetes .cwpkg: subir versiones al catálogo, vista previa, instalar, revertir y licencias.

Solo el superadmin (operador de la plataforma) usa estas operaciones en CWP 5.0. El catálogo y
las licencias por empresa quedan preparados para que en 5.x la propia empresa compre e instale.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.core.tenancy import system_scope, tenant_scope
from app.models.package import PackageInstall, PackageLicense, PackageRelease
from app.models.tenant import TENANT_ACTIVE, Tenant
from app.services.cwpkg import merge as M
from app.services.cwpkg.archive import OpenedPackage, PackageError, open_package
from app.services.cwpkg.plan import build_company_plan

logger = get_logger(__name__)


def _store_root() -> Path:
    root = Path(os.getenv("CWP_PACKAGES_STORE") or settings.CWP_PACKAGES_STORE)
    root.mkdir(parents=True, exist_ok=True)
    return root


def _open(data: bytes) -> OpenedPackage:
    return open_package(
        data,
        signing_key=settings.CWP_PACKAGE_SIGNING_KEY,
        require_signature=settings.CWP_PACKAGE_REQUIRE_SIGNATURE,
        max_bytes=settings.CWP_PACKAGE_MAX_MB * 1024 * 1024,
    )


def release_out(r: PackageRelease, *, installs: int | None = None) -> dict[str, Any]:
    m = r.manifest or {}
    return {
        "id": str(r.id), "paquete": r.package_id, "version": r.version, "nombre": r.name, "tipo": r.kind,
        "proveedor": r.vendor, "descripcion": r.description, "sha256": r.sha256, "firmado": r.signed,
        "tamano": r.size_bytes, "precio_cents": r.price_cents,
        "empresa": (m.get("empresa") or {}), "departamentos": m.get("departamentos") or [],
        "resumen": m.get("_resumen") or {},
        "subido": r.created_at.isoformat() if r.created_at else None, "instalaciones": installs,
    }


def install_out(i: PackageInstall, tenant: Optional[Tenant] = None) -> dict[str, Any]:
    return {
        "id": str(i.id), "empresa_id": str(i.tenant_id), "empresa": tenant.slug if tenant else None,
        "paquete": i.package_id, "version": i.version, "version_anterior": i.previous_version, "estado": i.status,
        "resumen": i.summary or {}, "opciones": i.options or {},
        "fecha": i.created_at.isoformat() if i.created_at else None,
        "revertido": i.reverted_at.isoformat() if i.reverted_at else None,
        "cambios": len(i.journal or []), "documentos": len(i.files_journal or []),
    }


# ─────────────────────────── catálogo ───────────────────────────


def upload_release(db: Session, data: bytes, *, user_id: Optional[str] = None,
                   filename: Optional[str] = None) -> tuple[PackageRelease, list[str], bool]:
    """Valida el paquete entero (manifiesto, firma y kits) y lo guarda en el catálogo.

    Devuelve (versión, avisos, creada). Subir dos veces el mismo fichero es idempotente; una
    versión ya publicada con otro contenido se rechaza (las versiones son inmutables)."""
    pkg = _open(data)
    try:
        cp = build_company_plan(pkg)
        m = pkg.manifest
        with system_scope():
            existing = db.query(PackageRelease).filter(PackageRelease.package_id == m.package_id,
                                                       PackageRelease.version == m.version).first()
            if existing is not None:
                if existing.sha256 == pkg.digest:
                    return existing, cp.warnings, False
                raise PackageError(f"La versión {m.version} de {m.package_id} ya existe con otro contenido: "
                                   "sube una versión nueva")
            dest = _store_root() / m.package_id / f"{m.version}.cwpkg"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            manifest = m.as_dict()
            manifest["_resumen"] = cp.counts()
            manifest["_fichero"] = filename
            r = PackageRelease(
                package_id=m.package_id, version=m.version, name=m.name, kind=m.kind, vendor=m.vendor,
                description=m.description, sha256=pkg.digest, signed=bool(pkg.signed and pkg.signature_valid),
                size_bytes=pkg.size_bytes, storage_path=str(dest), manifest=manifest, price_cents=m.price_cents,
                uploaded_by_user_id=user_id,
            )
            db.add(r)
            db.flush()
        return r, cp.warnings, True
    finally:
        pkg.cleanup()


def list_releases(db: Session) -> list[dict[str, Any]]:
    from sqlalchemy import func

    with system_scope():
        counts = dict(
            db.query(PackageInstall.release_id, func.count(PackageInstall.id))
            .filter(PackageInstall.status == "aplicado").group_by(PackageInstall.release_id).all()
        )
        rows = db.query(PackageRelease).order_by(PackageRelease.package_id, PackageRelease.created_at.desc()).all()
        return [release_out(r, installs=int(counts.get(r.id, 0))) for r in rows]


def get_release(db: Session, release_id: str) -> PackageRelease:
    with system_scope():
        r = db.get(PackageRelease, release_id)
    if r is None:
        raise PackageError("Versión de paquete no encontrada")
    return r


def _release_bytes(r: PackageRelease) -> bytes:
    p = Path(r.storage_path)
    if not p.is_file():
        raise PackageError("El fichero de esta versión ya no está en el almacén de paquetes")
    return p.read_bytes()


# ─────────────────────────── destino ───────────────────────────


def _target(db: Session, r: PackageRelease, tenant_slug: Optional[str]) -> tuple[Optional[Tenant], str]:
    slug = (tenant_slug or (r.manifest or {}).get("empresa", {}).get("slug") or "").strip().lower()
    if not slug:
        raise PackageError("Indica la empresa de destino (el paquete no trae empresa.slug)")
    with system_scope():
        t = db.query(Tenant).filter(Tenant.slug == slug).first()
    return t, slug


def preview(db: Session, release_id: str, *, tenant_slug: Optional[str] = None, overwrite: bool = False,
            owner_email: Optional[str] = None) -> dict[str, Any]:
    r = get_release(db, release_id)
    tenant, slug = _target(db, r, tenant_slug)
    if tenant is None and r.kind != "company":
        raise PackageError("Un complemento se instala en una empresa que ya existe")
    pkg = _open(_release_bytes(r))
    try:
        cp = build_company_plan(pkg, owner_email=owner_email)
        ctx = M.run(db, cp, tenant, dry_run=True, overwrite=overwrite, owner_email=owner_email)
        db.rollback()
        return {
            "paquete": release_out(r), "empresa": slug, "empresa_nueva": tenant is None,
            "version_instalada": getattr(ctx, "previous_version", None),
            "resumen": M.summarize(ctx), "elementos": ctx.items, "avisos": cp.warnings,
        }
    finally:
        pkg.cleanup()


def install(db: Session, release_id: str, *, tenant_slug: Optional[str] = None, overwrite: bool = False,
            owner_email: Optional[str] = None, owner_password_hash: Optional[str] = None,
            agents_active: Optional[bool] = None, user_id: Optional[str] = None,
            installer_email: Optional[str] = None) -> dict[str, Any]:
    """Instala (o actualiza) la versión en la empresa; si la empresa no existe y es un paquete de
    empresa, la crea. Todo en una transacción; los documentos se escriben tras confirmar."""
    from app.services.tenant_service import create_tenant, invalidate_tenant_cache

    r = get_release(db, release_id)
    tenant, slug = _target(db, r, tenant_slug)
    new_tenant = False
    pkg = _open(_release_bytes(r))
    try:
        cp = build_company_plan(pkg, owner_email=owner_email or installer_email, agents_active=agents_active)
        with system_scope():
            if tenant is None:
                if r.kind != "company":
                    raise PackageError("Un complemento se instala en una empresa que ya existe")
                tenant = create_tenant(
                    db, slug=slug, name=cp.manifest.company_name or r.name, status=TENANT_ACTIVE,
                    owner_email=owner_email, owner_password_hash=owner_password_hash,
                )
                tenant.settings = {**(tenant.settings or {}), "org_name": tenant.name, "paquete": r.package_id}
                db.flush()
                new_tenant = True
        ctx = M.run(db, cp, tenant, dry_run=False, overwrite=overwrite,
                    owner_email=owner_email or installer_email, new_tenant=new_tenant)
        with system_scope():
            inst = PackageInstall(
                tenant_id=tenant.id, release_id=r.id, package_id=r.package_id, version=r.version,
                previous_version=getattr(ctx, "previous_version", None), status="aplicado",
                fingerprints=ctx.fingerprints, journal=ctx.journal, files_journal=ctx.files_journal,
                summary={**M.summarize(ctx), "empresa_nueva": new_tenant, "avisos": cp.warnings[:200]},
                options={"sobrescribir": overwrite, "responsable": owner_email or installer_email,
                         "agentes_activos": agents_active},
                installed_by_user_id=user_id,
            )
            db.add(inst)
            M.license_upsert(db, str(tenant.id), r.package_id)
            db.flush()
        db.commit()
        invalidate_tenant_cache(tenant.slug)
        with tenant_scope(str(tenant.id)):
            written = M.write_files(ctx)
            conectores = _discover_tool_schemas(db, cp)
        logger.info("Paquete instalado", extra_data={"paquete": r.package_id, "version": r.version,
                                                    "empresa": tenant.slug, "documentos": written})
        return {"instalacion": install_out(inst, tenant), "elementos": ctx.items, "avisos": cp.warnings,
                "documentos_escritos": written, "conectores": conectores}
    except Exception:
        db.rollback()
        raise
    finally:
        pkg.cleanup()


def _discover_tool_schemas(db: Session, cp: Any) -> list[str]:
    """Descubre en vivo las tools de los MCP con endpoint para guardar sus esquemas de entrada. Sin
    esquema, el modelo recibiría parámetros genéricos que no son los de la tool. Si un servicio no
    responde, la instalación sigue y se descubre más tarde desde Conectores."""
    from app.models.mcp_server import McpServer
    from app.services.mcp_catalog_service import discover_mcp_tools

    lines = []
    for m in cp.mcps:
        if not m.get("host"):
            continue
        server = db.query(McpServer).filter(McpServer.slug == m["slug"]).first()
        if server is None:
            continue
        try:
            res = discover_mcp_tools(db, server)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            res = {"ok": False, "error": str(exc)}
        if res.get("ok"):
            lines.append(f"{m['slug']}: {len(res.get('tools') or [])} tools con esquema")
        else:
            lines.append(f"{m['slug']}: no responde ({str(res.get('error'))[:160]}); descúbrelo desde Conectores")
    return lines


def rollback(db: Session, install_id: str) -> dict[str, Any]:
    with system_scope():
        inst = db.get(PackageInstall, install_id)
        if inst is None:
            raise PackageError("Instalación no encontrada")
        tenant = db.get(Tenant, inst.tenant_id)
    try:
        stats = M.rollback(db, inst)
    except ValueError as exc:
        db.rollback()
        raise PackageError(str(exc)) from exc
    db.commit()
    return {"instalacion": install_out(inst, tenant), "resultado": stats}


def list_installs(db: Session, tenant_slug: Optional[str] = None) -> list[dict[str, Any]]:
    with system_scope():
        q = db.query(PackageInstall, Tenant).join(Tenant, Tenant.id == PackageInstall.tenant_id)
        if tenant_slug:
            q = q.filter(Tenant.slug == tenant_slug)
        return [install_out(i, t) for i, t in q.order_by(PackageInstall.created_at.desc()).limit(200).all()]


def list_licenses(db: Session, tenant_slug: Optional[str] = None) -> list[dict[str, Any]]:
    with system_scope():
        q = db.query(PackageLicense, Tenant).join(Tenant, Tenant.id == PackageLicense.tenant_id)
        if tenant_slug:
            q = q.filter(Tenant.slug == tenant_slug)
        return [{"empresa": t.slug, "paquete": lic.package_id, "estado": lic.status, "origen": lic.source,
                 "hasta": lic.valid_until.isoformat() if lic.valid_until else None,
                 "desde": lic.created_at.isoformat() if lic.created_at else None}
                for lic, t in q.order_by(Tenant.slug).all()]


def set_license(db: Session, tenant_slug: str, package_id: str, status: str,
                valid_until: Optional[datetime] = None) -> None:
    if status not in ("activa", "caducada", "revocada"):
        raise PackageError("Estado de licencia no válido")
    with system_scope():
        t = db.query(Tenant).filter(Tenant.slug == tenant_slug).first()
        if t is None:
            raise PackageError("Empresa no encontrada")
        lic = M.license_upsert(db, str(t.id), package_id)
        lic.status, lic.valid_until = status, valid_until
        db.commit()
