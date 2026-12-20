"""Mis documentos (CWP 7.0): documentos de la empresa por ámbito.

- ``ambito=general``: compartido entre todos los departamentos (department_id NULL).
- ``ambito=departamento``: solo lo ve el departamento del que lo sube/usa.

Personas: GET/POST/DELETE /api/documentos. Agentes: /api/internal/documentos,
llamado por las tools docs_* del MCP utils con el token interno compartido.
"""
from __future__ import annotations

import base64
import hashlib
import os
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_page_edit, require_page_view
from app.core.tenancy import current_department_id, mark_general, system_scope, tenant_scope
from app.models.document import Document
from app.services.local_file_store import LocalFileStore

router = APIRouter()
internal = APIRouter()

MAX_SIZE = int(os.getenv("DOCS_MAX_BYTES", str(50 * 1024 * 1024)))
_INTERNAL_TOKEN = os.getenv("CWP_INTERNAL_TOKEN", "")


def _store() -> LocalFileStore:
    return LocalFileStore(os.environ["LOCAL_STORAGE_ROOT"], "documentos")


def _ref(doc_id: str, dept_id: Optional[str], filename: str) -> str:
    scope = dept_id or "general"
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in filename)[:120]
    return f"{scope}/{doc_id}-{safe}"


def _out(d: Document) -> dict:
    return {"id": str(d.id), "filename": d.filename, "content_type": d.content_type,
            "size_bytes": d.size_bytes, "sha256": d.sha256,
            "ambito": "general" if d.department_id is None else "departamento",
            "department_id": str(d.department_id) if d.department_id else None,
            "origen": d.uploaded_by_kind, "autor": d.uploaded_by_label,
            "created_at": d.created_at.isoformat()}


def _visible_q(db: Session, dept_id: Optional[str]):
    q = db.query(Document)
    if dept_id:
        q = q.filter((Document.department_id == dept_id) | (Document.department_id.is_(None)))
    else:
        q = q.filter(Document.department_id.is_(None))
    return q


# ─────────────────────────── API de personas ───────────────────────────


@router.get("")
def list_documents(ambito: Optional[str] = None, db: Session = Depends(get_db),
                   user=Depends(require_page_view("documentos"))):
    dept = current_department_id()
    q = _visible_q(db, dept)
    if ambito == "general":
        q = q.filter(Document.department_id.is_(None))
    elif ambito == "departamento" and dept:
        q = q.filter(Document.department_id == dept)
    docs = q.order_by(Document.created_at.desc()).limit(500).all()
    return {"documentos": [_out(d) for d in docs], "department_id": dept}


@router.post("")
async def upload_document(fichero: UploadFile = File(...), ambito: str = Form("departamento"),
                          db: Session = Depends(get_db), user=Depends(require_page_edit("documentos"))):
    content = await fichero.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(413, f"El fichero supera {MAX_SIZE // 1024 // 1024} MB")
    dept = current_department_id() if ambito != "general" else None
    import uuid as _uuid
    doc = Document(filename=fichero.filename or "documento",
                   content_type=fichero.content_type or "application/octet-stream",
                   size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest(),
                   uploaded_by_kind="persona", uploaded_by_ref=str(getattr(user, "id", "")),
                   uploaded_by_label=getattr(user, "name", None) or getattr(user, "email", "persona"))
    doc.id = str(_uuid.uuid4())
    doc.storage_ref = _ref(doc.id, dept, doc.filename)
    if dept is None:
        mark_general(doc)
    db.add(doc)
    db.flush()
    _store().save(doc.storage_ref, content)
    db.commit()
    return _out(doc)


@router.get("/{doc_id}/download")
def download_document(doc_id: str, db: Session = Depends(get_db),
                      user=Depends(require_page_view("documentos"))):
    doc = db.get(Document, doc_id)
    if not doc or (doc.department_id and doc.department_id != current_department_id()):
        raise HTTPException(404, "Documento no encontrado")
    try:
        data = _store().resolve(doc.storage_ref).read_bytes()
    except Exception:
        raise HTTPException(404, "Fichero no disponible")
    return Response(content=data, media_type=doc.content_type,
                    headers={"Content-Disposition": f'attachment; filename="{doc.filename}"'})


@router.delete("/{doc_id}")
def delete_document(doc_id: str, db: Session = Depends(get_db),
                    user=Depends(require_page_edit("documentos"))):
    doc = db.get(Document, doc_id)
    if not doc or (doc.department_id and doc.department_id != current_department_id()):
        raise HTTPException(404, "Documento no encontrado")
    try:
        _store().resolve(doc.storage_ref).unlink(missing_ok=True)
    except Exception:
        pass
    db.delete(doc)
    db.commit()
    return {"ok": True}


@router.get("/adjuntos")
def list_adjuntos(origen: Optional[str] = None, db: Session = Depends(get_db),
                  user=Depends(require_page_view("documentos"))):
    """Ficheros generados o subidos en los chats del tenant (área «Conversaciones»).

    Cruza conversation_files con su sesión y agente para que las personas
    encuentren lo que los agentes les entregaron en cada conversación.
    """
    from app.models.agent import Agent
    from app.models.conversation import ConversationSession
    from app.models.conversation_file import ConversationFile

    q = (db.query(ConversationFile, ConversationSession, Agent)
         .join(ConversationSession, ConversationFile.session_id == ConversationSession.id)
         .join(Agent, ConversationSession.agent_id == Agent.id))
    if origen in ("agente", "persona"):
        q = q.filter(ConversationFile.origin == origen)
    rows = q.order_by(ConversationFile.created_at.desc()).limit(300).all()
    return {"adjuntos": [{
        "id": str(cf.id),
        "filename": cf.filename,
        "content_type": cf.content_type,
        "size_bytes": cf.size_bytes,
        "origen": cf.origin,
        "agente": ag.name,
        "sesion_id": str(cf.session_id),
        "sesion": ses.correlation_id,
        "created_at": cf.created_at.isoformat(),
        "download_url": f"/api/inbox/sessions/{cf.session_id}/files/{cf.id}/download",
    } for cf, ses, ag in rows]}


# ─────────────────────────── API interna para agentes (MCP utils) ───────────────────────────


from app.core.internal_auth import check_internal as _check_token


def _check_internal(token: Optional[str]) -> str:
    _check_token(token)
    return ""


def _agent_tenant_id(db: Session, tenant: str) -> str:
    """slug o uuid → uuid del tenant (mismo patrón que workspace_db)."""
    row = db.execute(
        text("SELECT id FROM tenants WHERE slug = :t OR id::text = :t"), {"t": tenant}
    ).first()
    if not row:
        raise HTTPException(404, f"Empresa «{tenant}» no encontrada")
    return str(row[0])


class DocAgentIn(BaseModel):
    tenant: str
    filename: str
    content_base64: str
    content_type: str = "application/octet-stream"
    ambito: str = "departamento"
    agente: str = ""
    department_id: Optional[str] = None


@internal.get("/list")
def agent_docs_list(tenant: str = Query(...), dept_id: Optional[str] = Query(None),
                    token: Optional[str] = Header(None, alias="X-CWP-Internal"),
                    db: Session = Depends(get_db)):
    _check_internal(token)
    with system_scope():
        tid = _agent_tenant_id(db, tenant)
    with tenant_scope(tid):
        docs = _visible_q(db, dept_id).order_by(Document.created_at.desc()).limit(200).all()
        return {"documentos": [_out(d) for d in docs]}


@internal.get("/get/{doc_id}")
def agent_docs_get(doc_id: str, tenant: str = Query(...), dept_id: Optional[str] = Query(None),
                   token: Optional[str] = Header(None, alias="X-CWP-Internal"),
                   db: Session = Depends(get_db)):
    _check_internal(token)
    with system_scope():
        tid = _agent_tenant_id(db, tenant)
    with tenant_scope(tid):
        doc = db.get(Document, doc_id)
        if not doc or (doc.department_id and dept_id and str(doc.department_id) != dept_id):
            raise HTTPException(404, "Documento no encontrado")
        try:
            data = _store().resolve(doc.storage_ref).read_bytes()
        except Exception:
            raise HTTPException(404, "Fichero no disponible")
        out = _out(doc)
        out["content_base64"] = base64.b64encode(data).decode()
        return out


@internal.post("/put")
def agent_docs_put(data: DocAgentIn, token: Optional[str] = Header(None, alias="X-CWP-Internal"),
                   db: Session = Depends(get_db)):
    _check_internal(token)
    content = base64.b64decode(data.content_base64)
    if len(content) > MAX_SIZE:
        raise HTTPException(413, "El fichero supera el límite")
    dept = data.department_id if data.ambito != "general" else None
    with system_scope():
        tid = _agent_tenant_id(db, data.tenant)
    with tenant_scope(tid):
        if dept is not None:
            ok_dept = db.execute(
                text("SELECT 1 FROM departments WHERE id::text = :d AND tenant_id::text = :t"),
                {"d": dept, "t": tid},
            ).first()
            if not ok_dept:
                raise HTTPException(404, "Departamento no encontrado en la empresa")
        import uuid as _uuid
        doc = Document(filename=data.filename, content_type=data.content_type,
                       size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest(),
                       uploaded_by_kind="agente", uploaded_by_ref=data.agente or None,
                       uploaded_by_label=data.agente or "agente")
        doc.id = str(_uuid.uuid4())
        doc.storage_ref = _ref(doc.id, dept, doc.filename)
        if dept is None:
            mark_general(doc)
        else:
            doc.department_id = dept
        db.add(doc)
        db.flush()
        _store().save(doc.storage_ref, content)
        db.commit()
        return _out(doc)
