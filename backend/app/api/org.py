"""API de organización híbrida y mapa de procesos.

Lectura: permiso de página (organigrama / procesos). Escritura: EDIT_PAGE_* + CSRF.
Cada cambio queda en auditoría.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_any_page_view, require_page_edit, require_page_view
from app.models.user import User
from app.schemas.org import (
    PersonPatch,
    PersonPayload,
    PositionPatch,
    PositionPayload,
    ProcessPayload,
    UnitPatch,
    UnitPayload,
)
from app.services import org_service as svc

router = APIRouter()

_view_org = require_page_view("organigrama")
_edit_org = require_page_edit("organigrama")
_view_proc = require_page_view("procesos")
_edit_proc = require_page_edit("procesos")
_view_any = require_any_page_view(["organigrama", "procesos"])


def _audit(db: Session, user: User, action: str, detail: str) -> None:
    from app.services.inbox_service import record_audit

    record_audit(
        db,
        correlation_id="organizacion",
        actor_type="user",
        actor_label=user.email,
        action=action,
        detail=detail,
        user_id=user.id,
    )
    db.commit()


@router.get("/meta")
def get_meta(_: User = Depends(_view_any)):
    return svc.meta()


@router.get("/overview")
def get_overview(db: Session = Depends(get_db), _: User = Depends(_view_any)):
    return svc.build_overview(db)


# ─────────── organigrama ───────────


@router.get("/chart")
def get_chart(db: Session = Depends(get_db), _: User = Depends(_view_any)):
    return svc.build_chart(db)


@router.post("/units", status_code=201)
def create_unit(payload: UnitPayload, db: Session = Depends(get_db), user: User = Depends(_edit_org)):
    unit = svc.create_unit(db, payload.model_dump())
    _audit(db, user, "ORG_UNIT_CREATE", unit.name)
    return {"id": unit.id}


@router.patch("/units/{unit_id}")
def update_unit(unit_id: str, payload: UnitPatch, db: Session = Depends(get_db), user: User = Depends(_edit_org)):
    unit = svc.update_unit(db, unit_id, payload.model_dump(exclude_unset=True))
    _audit(db, user, "ORG_UNIT_UPDATE", unit.name)
    return {"id": unit.id}


@router.delete("/units/{unit_id}", status_code=204)
def delete_unit(unit_id: str, db: Session = Depends(get_db), user: User = Depends(_edit_org)):
    svc.delete_unit(db, unit_id)
    _audit(db, user, "ORG_UNIT_DELETE", unit_id)
    return Response(status_code=204)


@router.post("/positions", status_code=201)
def create_position(payload: PositionPayload, db: Session = Depends(get_db), user: User = Depends(_edit_org)):
    pos = svc.create_position(db, payload.model_dump())
    _audit(db, user, "ORG_POSITION_CREATE", f"{pos.code} · {pos.title}")
    return {"id": pos.id}


@router.patch("/positions/{position_id}")
def update_position(
    position_id: str, payload: PositionPatch, db: Session = Depends(get_db), user: User = Depends(_edit_org)
):
    pos = svc.update_position(db, position_id, payload.model_dump(exclude_unset=True))
    _audit(db, user, "ORG_POSITION_UPDATE", f"{pos.code} · {pos.title}")
    return {"id": pos.id}


@router.delete("/positions/{position_id}", status_code=204)
def delete_position(position_id: str, db: Session = Depends(get_db), user: User = Depends(_edit_org)):
    svc.delete_position(db, position_id)
    _audit(db, user, "ORG_POSITION_DELETE", position_id)
    return Response(status_code=204)


@router.post("/people", status_code=201)
def create_person(payload: PersonPayload, db: Session = Depends(get_db), user: User = Depends(_edit_org)):
    person = svc.create_person(db, payload.model_dump())
    _audit(db, user, "ORG_PERSON_CREATE", person.full_name)
    return {"id": person.id}


@router.patch("/people/{person_id}")
def update_person(person_id: str, payload: PersonPatch, db: Session = Depends(get_db), user: User = Depends(_edit_org)):
    person = svc.update_person(db, person_id, payload.model_dump(exclude_unset=True))
    _audit(db, user, "ORG_PERSON_UPDATE", person.full_name)
    return {"id": person.id}


@router.delete("/people/{person_id}", status_code=204)
def delete_person(person_id: str, db: Session = Depends(get_db), user: User = Depends(_edit_org)):
    svc.delete_person(db, person_id)
    _audit(db, user, "ORG_PERSON_DELETE", person_id)
    return Response(status_code=204)


# ─────────── procesos ───────────


@router.get("/processes")
def list_processes(db: Session = Depends(get_db), _: User = Depends(_view_proc)):
    return svc.list_processes(db)


@router.get("/processes/{process_id}")
def get_process(process_id: str, db: Session = Depends(get_db), _: User = Depends(_view_proc)):
    return svc.get_process(db, process_id)


@router.get("/processes/{process_id}/live")
def get_process_live(process_id: str, dias: int = 7, refrescar: bool = False, db: Session = Depends(get_db),
                     user: User = Depends(_view_proc)):
    """Estado de ejecución del proceso: instancias por paso, trabajo de los agentes y bloqueos."""
    from app.services.process_live import build_live

    return build_live(db, user, process_id, days=dias, refresh=refrescar)


@router.post("/processes", status_code=201)
def create_process(payload: ProcessPayload, db: Session = Depends(get_db), user: User = Depends(_edit_proc)):
    out = svc.create_process(db, payload.model_dump())
    _audit(db, user, "ORG_PROCESS_CREATE", f"{out['code']} · {out['name']}")
    return out


@router.put("/processes/{process_id}")
def update_process(
    process_id: str, payload: ProcessPayload, db: Session = Depends(get_db), user: User = Depends(_edit_proc)
):
    out = svc.update_process(db, process_id, payload.model_dump())
    _audit(db, user, "ORG_PROCESS_UPDATE", f"{out['code']} · {out['name']}")
    return out


@router.delete("/processes/{process_id}", status_code=204)
def delete_process(process_id: str, db: Session = Depends(get_db), user: User = Depends(_edit_proc)):
    svc.delete_process(db, process_id)
    _audit(db, user, "ORG_PROCESS_DELETE", process_id)
    return Response(status_code=204)
