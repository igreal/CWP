"""API interna de workspace DB — solo agentes vía MCP (token X-CWP-Internal).

Espejo de /api/internal/documentos: un único dueño de datos (el backend), los
MCP proxian. El tenant/dept llegan por parámetro desde el cwp_ctx del agente.
"""
from __future__ import annotations

import os
from typing import Any, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenancy import system_scope
from app.services import workspace_db as WDB

internal = APIRouter()

_INTERNAL_TOKEN = os.getenv("CWP_INTERNAL_TOKEN", "")


from app.core.internal_auth import check_internal as _check_token


def _check(token: Optional[str]) -> None:
    _check_token(token)


def _tenant_id(db: Session, tenant: str) -> str:
    """slug o uuid → uuid del tenant."""
    row = db.execute(
        text("SELECT id FROM tenants WHERE slug = :t OR id::text = :t"), {"t": tenant}
    ).first()
    if not row:
        raise HTTPException(404, f"Empresa «{tenant}» no encontrada")
    return str(row[0])


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


class TablaIn(BaseModel):
    tenant: str
    nombre: str
    columnas: list[dict] = []
    descripcion: str = ""
    ambito: str = "departamento"
    department_id: Optional[str] = None
    agente: str = ""


class FilasIn(BaseModel):
    tenant: str
    department_id: Optional[str] = None
    filas: list[dict] = []


class UpdateIn(BaseModel):
    tenant: str
    department_id: Optional[str] = None
    filtro: dict = {}
    cambios: dict = {}


@internal.get("/tablas")
def tablas(tenant: str = Query(...), dept_id: Optional[str] = Query(None),
           token: Optional[str] = Header(None, alias="X-CWP-Internal"),
           db: Session = Depends(get_db)):
    _check(token)
    with system_scope():
        tid = _tenant_id(db, tenant)
        return {"tablas": WDB.list_tables(db, tid, dept_id)}


@internal.post("/tablas")
def crear_tabla(data: TablaIn, token: Optional[str] = Header(None, alias="X-CWP-Internal"),
                db: Session = Depends(get_db)):
    _check(token)
    dept = data.department_id if data.ambito != "general" else None
    with system_scope():
        tid = _tenant_id(db, data.tenant)
        return _wrap(WDB.create_table, db, tid, dept, data.nombre,
                     data.columnas, data.descripcion, data.agente)


@internal.get("/{slug}/filas")
def leer(slug: str, tenant: str = Query(...), dept_id: Optional[str] = Query(None),
         filtro: Optional[str] = Query(None), limite: int = Query(200),
         token: Optional[str] = Header(None, alias="X-CWP-Internal"),
         db: Session = Depends(get_db)):
    _check(token)
    import json as _json
    f = _json.loads(filtro) if filtro else None
    with system_scope():
        _tenant_id(db, tenant)  # valida
        tid = _tenant_id(db, tenant)
        return _wrap(WDB.read_rows, db, tid, dept_id, slug, f, limite)


@internal.post("/{slug}/filas")
def insertar(slug: str, data: FilasIn, token: Optional[str] = Header(None, alias="X-CWP-Internal"),
             db: Session = Depends(get_db)):
    _check(token)
    with system_scope():
        tid = _tenant_id(db, data.tenant)
        return _wrap(WDB.insert_rows, db, tid, data.department_id, slug, data.filas)


@internal.put("/{slug}/filas")
def actualizar(slug: str, data: UpdateIn, token: Optional[str] = Header(None, alias="X-CWP-Internal"),
               db: Session = Depends(get_db)):
    _check(token)
    with system_scope():
        tid = _tenant_id(db, data.tenant)
        return _wrap(WDB.update_rows, db, tid, data.department_id, slug, data.filtro, data.cambios)


@internal.delete("/{slug}/filas")
def borrar(slug: str, tenant: str = Query(...), dept_id: Optional[str] = Query(None),
           filtro: Optional[str] = Query(None), token: Optional[str] = Header(None, alias="X-CWP-Internal"),
           db: Session = Depends(get_db)):
    _check(token)
    import json as _json
    f = _json.loads(filtro) if filtro else {}
    with system_scope():
        tid = _tenant_id(db, tenant)
        return _wrap(WDB.delete_rows, db, tid, dept_id, slug, f)


@internal.delete("/tablas/{slug}")
def eliminar_tabla(slug: str, tenant: str = Query(...), dept_id: Optional[str] = Query(None),
                   token: Optional[str] = Header(None, alias="X-CWP-Internal"),
                   db: Session = Depends(get_db)):
    _check(token)
    with system_scope():
        tid = _tenant_id(db, tenant)
        return _wrap(WDB.drop_table, db, tid, dept_id, slug)
