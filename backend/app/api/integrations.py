"""Integraciones de la empresa: Google (OAuth web) y ficheros de ContaPlus."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_page_edit, require_page_view
from app.core.tenancy import require_tenant_id
from app.services import contaplus_files as CF
from app.services import integration_service as IS

router = APIRouter()


@router.get("")
def list_integrations(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    return {"integraciones": IS.integrations_summary(db)}


# ─────────────────────────── Google ───────────────────────────


@router.post("/google/conectar")
def google_connect(db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    try:
        url = IS.google_authorize_url(require_tenant_id(), str(user.id), login_hint=user.email or "")
    except IS.IntegrationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"url": url}


@router.delete("/google")
def google_disconnect(db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    return {"ok": IS.disconnect(db, IS.GOOGLE)}


class PrepararIn(BaseModel):
    nombre: Optional[str] = None
    demo: bool = False


@router.post("/google/preparar")
def google_prepare(data: PrepararIn, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    """Crea en el Drive de la empresa las carpetas, el registro maestro y las plantillas."""
    from app.models.mcp_server import McpServer
    from app.models.mcp_tool import McpTool
    from app.services.mcp_client import call_mcp_tool
    from app.services.tenant_service import current_org_name

    if IS.google_access_token(db) is None:
        raise HTTPException(status_code=400, detail="Conecta primero la cuenta de Google.")
    tool = db.query(McpTool).filter(McpTool.name == "google_preparar_espacio").first()
    server = db.get(McpServer, tool.server_id) if tool else None
    if server is None:
        server = db.query(McpServer).filter(McpServer.slug.ilike("%docs%")).first()
    if server is None:
        raise HTTPException(status_code=400, detail="La empresa no tiene el conector de Google Docs.")
    args = {"nombre_organizacion": data.nombre or current_org_name(), "demo": data.demo}
    ctx = IS.build_mcp_ctx(db, "google_preparar_espacio", server.slug)
    if ctx:
        args[IS.CTX_ARG] = ctx
    result = call_mcp_tool(server, "google_preparar_espacio", args)
    payload = result.get("data") if result.get("ok") else result
    if not isinstance(payload, dict) or not payload.get("ok"):
        err = (payload or {}).get("error") if isinstance(payload, dict) else None
        raise HTTPException(status_code=502, detail=str(err or result.get("error") or "Fallo al preparar Google"))
    return payload


# ─────────────────────────── ContaPlus ───────────────────────────


def _cf_error(exc: Exception) -> HTTPException:
    if isinstance(exc, FileNotFoundError):
        return HTTPException(status_code=404, detail="No encontrado")
    return HTTPException(status_code=400, detail=str(exc))


@router.get("/contaplus/empresas")
def contaplus_companies(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    return {"empresas": CF.list_companies(db)}


@router.post("/contaplus/empresas")
async def contaplus_upload(
    codigo: str = Form(...),
    nombre: str = Form(""),
    comunidad: str = Form(""),
    ficheros: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("config")),
):
    items = []
    total = 0
    for f in ficheros:
        data = await f.read(CF.MAX_UPLOAD_BYTES + 1 - total)
        total += len(data)
        if total > CF.MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="La subida supera 200 MB.")
        items.append((f.filename or "", data))
    try:
        return CF.save_company_files(db, codigo, items, nombre, comunidad)
    except CF.ContaPlusFilesError as exc:
        raise _cf_error(exc) from exc


class EmpresaCP(BaseModel):
    nombre: Optional[str] = None
    comunidad: Optional[str] = None


@router.patch("/contaplus/empresas/{codigo}")
def contaplus_update(codigo: str, data: EmpresaCP, db: Session = Depends(get_db),
                     user=Depends(require_page_edit("config"))):
    try:
        return CF.update_company(db, codigo, data.nombre, data.comunidad)
    except CF.ContaPlusFilesError as exc:
        raise _cf_error(exc) from exc


@router.delete("/contaplus/empresas/{codigo}")
def contaplus_delete(codigo: str, db: Session = Depends(get_db), user=Depends(require_page_edit("config"))):
    try:
        CF.delete_company(db, codigo)
    except CF.ContaPlusFilesError as exc:
        raise _cf_error(exc) from exc
    return {"ok": True}


@router.get("/contaplus/lotes")
def contaplus_batches(db: Session = Depends(get_db), user=Depends(require_page_view("config"))):
    return {"lotes": CF.list_batches(db)}


@router.get("/contaplus/lotes/{codigo}/{lote}/descargar")
def contaplus_download(codigo: str, lote: str, estado: str = "pendientes", db: Session = Depends(get_db),
                       user=Depends(require_page_view("config"))):
    try:
        data = CF.batch_zip(db, codigo, lote, estado)
    except (CF.ContaPlusFilesError, FileNotFoundError) as exc:
        raise _cf_error(exc) from exc
    return Response(content=data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{codigo}-{lote}.zip"'})


@router.post("/contaplus/lotes/{codigo}/{lote}/importado")
def contaplus_mark_imported(codigo: str, lote: str, db: Session = Depends(get_db),
                            user=Depends(require_page_edit("config"))):
    try:
        return CF.mark_imported(db, codigo, lote)
    except (CF.ContaPlusFilesError, FileNotFoundError) as exc:
        raise _cf_error(exc) from exc
