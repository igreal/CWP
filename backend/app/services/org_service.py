"""Organigrama híbrido, mapa de procesos y gap de implantación de IA (CWM).

Modelo de gap
-------------
Cada responsabilidad de un puesto y cada paso de un proceso es una unidad de trabajo con:

- decisión DARA: delegar (a un digital worker), automatizar (regla o herramienta, sin juicio),
  rediseñar, abandonar o mantener (se queda en la persona);
- nivel de autonomía actual y objetivo (0 manual · 1 asistido · 2 sombra · 3 HITL · 4 HOTL · 5 HOOTL);
- el digital worker (agente CWP) que la ejecuta o la ejecutará.

gap = objetivo − actual (niveles). «Digital worker por construir»: se delega con objetivo ≥ sombra
y aún no hay agente asignado. Las reglas del organigrama híbrido (CWM §17.2) y la regla de honestidad
DARA (§16.1) se evalúan como alertas.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from typing import Any, Iterable, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.services.sonny import sonny_seed
from app.models.org import (
    OrgPerson,
    OrgPersonAgent,
    OrgPosition,
    OrgProcess,
    OrgProcessStep,
    OrgUnit,
)

LEVELS: list[dict[str, Any]] = [
    {"value": 0, "key": "manual", "label": "Manual", "hint": "Lo hace una persona sin IA."},
    {"value": 1, "key": "asistido", "label": "Asistido", "hint": "La persona trabaja con un copiloto."},
    {"value": 2, "key": "sombra", "label": "Sombra", "hint": "El agente lo hace en paralelo; aún no cuenta."},
    {"value": 3, "key": "hitl", "label": "HITL", "hint": "El agente ejecuta; una persona aprueba cada caso."},
    {"value": 4, "key": "hotl", "label": "HOTL", "hint": "El agente ejecuta; una persona supervisa y puede parar."},
    {"value": 5, "key": "hootl", "label": "HOOTL", "hint": "Autónomo, con auditoría posterior."},
]

DARA: list[dict[str, str]] = [
    {"key": "delegar", "label": "Delegar", "hint": "Lo asume un digital worker."},
    {"key": "automatizar", "label": "Automatizar", "hint": "Regla o herramienta sin juicio."},
    {"key": "redisenar", "label": "Rediseñar", "hint": "Cambiar el trabajo antes de automatizarlo."},
    {"key": "abandonar", "label": "Abandonar", "hint": "Dejar de hacerlo."},
    {"key": "mantener", "label": "Mantener", "hint": "Se queda en la persona."},
]

STEP_KINDS: list[dict[str, str]] = [
    {"key": "inicio", "label": "Inicio"},
    {"key": "tarea", "label": "Tarea"},
    {"key": "accion", "label": "Acción de sistema"},
    {"key": "decision", "label": "Decisión"},
    {"key": "espera", "label": "Espera"},
    {"key": "aprobacion", "label": "Aprobación"},
    {"key": "fin", "label": "Fin"},
]

LANE_KINDS: list[dict[str, str]] = [
    {"key": "humano", "label": "Persona / equipo"},
    {"key": "agente", "label": "Digital worker"},
    {"key": "sistema", "label": "Herramienta / sistema"},
    {"key": "externo", "label": "Externo (cliente, organismo)"},
]

UNIT_KINDS = [
    {"key": "direccion", "label": "Dirección"},
    {"key": "area", "label": "Área"},
    {"key": "equipo", "label": "Equipo"},
]

DW_LEVEL = 2  # a partir de «sombra» el trabajo lo hace un agente
FLOW_KINDS = {"inicio", "fin"}  # no son trabajo: no cuentan para el gap
DARA_HONESTY_MIN_ITEMS = 5
DARA_HONESTY_RATIO = 0.10


def meta() -> dict[str, Any]:
    return {
        "levels": LEVELS,
        "dara": DARA,
        "step_kinds": STEP_KINDS,
        "lane_kinds": LANE_KINDS,
        "unit_kinds": UNIT_KINDS,
        "dw_level": DW_LEVEL,
    }


# ─────────────────────────── gap ───────────────────────────


def evaluate_item(
    *, dara: Optional[str], current: int, target: int, agent_id: Optional[str]
) -> dict[str, Any]:
    current = max(0, min(5, int(current or 0)))
    target = max(0, min(5, int(target or 0)))
    if not dara:
        status = "sin_clasificar"
        gap = 0
    elif dara == "abandonar":
        status = "abandonar"
        gap = 0
    else:
        # «mantener» también puede tener gap: la persona sigue, pero con copiloto (asistido).
        gap = max(0, target - current)
        status = "con_gap" if gap > 0 else "en_objetivo"
    needs_dw = dara == "delegar" and target >= DW_LEVEL and not agent_id
    return {
        "dara": dara,
        "current_level": current,
        "target_level": target,
        "gap": gap,
        "status": status,
        "needs_dw": needs_dw,
    }


def aggregate(evals: Iterable[dict[str, Any]]) -> dict[str, Any]:
    evals = list(evals)
    by_dara: dict[str, int] = defaultdict(int)
    classified = [e for e in evals if e["dara"]]
    for e in classified:
        by_dara[e["dara"]] += 1
    measurable = [e for e in classified if e["dara"] != "abandonar"]
    with_target = [e for e in measurable if e["target_level"] > 0]
    target_sum = sum(e["target_level"] for e in with_target)
    reached_sum = sum(min(e["current_level"], e["target_level"]) for e in with_target)

    def _avg(key: str) -> Optional[float]:
        if not measurable:
            return None
        return round(sum(e[key] for e in measurable) / len(measurable), 2)

    return {
        "items": len(evals),
        "clasificados": len(classified),
        "sin_clasificar": len(evals) - len(classified),
        "con_gap": sum(1 for e in evals if e["status"] == "con_gap"),
        "en_objetivo": sum(1 for e in evals if e["status"] == "en_objetivo"),
        "a_abandonar": by_dara.get("abandonar", 0),
        "dw_por_construir": sum(1 for e in evals if e["needs_dw"]),
        "con_ia_actual": sum(1 for e in measurable if e["current_level"] >= DW_LEVEL),
        "con_ia_objetivo": sum(1 for e in measurable if e["target_level"] >= DW_LEVEL),
        "nivel_actual": _avg("current_level"),
        "nivel_objetivo": _avg("target_level"),
        "gap_niveles": sum(e["gap"] for e in evals),
        "avance_pct": round(100 * reached_sum / target_sum) if target_sum else None,
        "por_dara": {d["key"]: by_dara.get(d["key"], 0) for d in DARA},
    }


# ─────────────────────────── helpers ───────────────────────────


def _get_or_404(db: Session, model, obj_id: str, label: str):
    obj = db.get(model, obj_id) if obj_id else None
    if not obj:
        raise HTTPException(status_code=404, detail=f"{label} no encontrado")
    return obj


def _check_agent_ids(db: Session, ids: Iterable[Optional[str]]) -> None:
    wanted = {i for i in ids if i}
    if not wanted:
        return
    found = {a.id for a in db.query(Agent.id).filter(Agent.id.in_(wanted)).all()}
    missing = wanted - found
    if missing:
        raise HTTPException(status_code=400, detail=f"Agente no encontrado: {sorted(missing)[0]}")


def _agent_brief(agent: Agent) -> dict[str, Any]:
    return {
        "id": agent.id,
        "slug": agent.slug,
        "name": agent.name,
        "icon": agent.icon,
        "status": agent.status,
        "mode": agent.mode,
        "enabled": bool(agent.enabled),
        "sonny": sonny_seed(agent),
    }


def _active_agents(db: Session) -> list[Agent]:
    return (
        db.query(Agent)
        .filter(Agent.status != "archivado")
        .order_by(Agent.name)
        .all()
    )


def _responsibility_eval(item: dict[str, Any]) -> dict[str, Any]:
    return evaluate_item(
        dara=item.get("dara"),
        current=item.get("current_level", 0),
        target=item.get("target_level", 0),
        agent_id=item.get("agent_id"),
    )


def _step_agent_id(step: OrgProcessStep, lanes: dict[str, dict[str, Any]]) -> Optional[str]:
    """El agente del paso, o el del carril si el paso está en el carril de un digital worker."""
    if step.agent_id:
        return step.agent_id
    lane = lanes.get(step.lane_key or "") or {}
    return lane.get("agent_id") if lane.get("kind") == "agente" else None


def _step_eval(step: OrgProcessStep, lanes: dict[str, dict[str, Any]]) -> Optional[dict[str, Any]]:
    if step.kind in FLOW_KINDS:
        return None
    return evaluate_item(
        dara=step.dara,
        current=step.current_level,
        target=step.target_level,
        agent_id=_step_agent_id(step, lanes),
    )


def _unit_descendants(units: list[OrgUnit]) -> dict[str, set[str]]:
    children: dict[Optional[str], list[str]] = defaultdict(list)
    for u in units:
        children[u.parent_id].append(u.id)
    out: dict[str, set[str]] = {}

    def walk(uid: str, seen: set[str]) -> set[str]:
        if uid in seen:  # ciclo defensivo
            return set()
        seen = seen | {uid}
        acc = {uid}
        for c in children.get(uid, []):
            acc |= walk(c, seen)
        return acc

    for u in units:
        out[u.id] = walk(u.id, set())
    return out


# ─────────────────────────── organigrama ───────────────────────────


def build_chart(db: Session) -> dict[str, Any]:
    units = db.query(OrgUnit).order_by(OrgUnit.sort_order, OrgUnit.name).all()
    positions = db.query(OrgPosition).order_by(OrgPosition.sort_order, OrgPosition.title).all()
    people = (
        db.query(OrgPerson)
        .filter(OrgPerson.is_active.is_(True))
        .order_by(OrgPerson.sort_order, OrgPerson.full_name)
        .all()
    )
    links = db.query(OrgPersonAgent).all()
    agents = _active_agents(db)
    agent_by_id = {a.id: a for a in agents}

    links_by_person: dict[str, list[OrgPersonAgent]] = defaultdict(list)
    people_by_agent: dict[str, list[dict[str, str]]] = defaultdict(list)
    person_by_id = {p.id: p for p in people}
    for link in links:
        if link.agent_id not in agent_by_id or link.person_id not in person_by_id:
            continue
        links_by_person[link.person_id].append(link)
        people_by_agent[link.agent_id].append(
            {"person_id": link.person_id, "name": person_by_id[link.person_id].full_name, "relation": link.relation}
        )

    people_by_position: dict[str, list[OrgPerson]] = defaultdict(list)
    for p in people:
        if p.position_id:
            people_by_position[p.position_id].append(p)

    pos_out: list[dict[str, Any]] = []
    evals_by_position: dict[str, list[dict[str, Any]]] = {}
    for pos in positions:
        resp_out = []
        evals = []
        for raw in pos.responsibilities or []:
            ev = _responsibility_eval(raw)
            evals.append(ev)
            agent = agent_by_id.get(raw.get("agent_id") or "")
            resp_out.append(
                {
                    **raw,
                    **ev,
                    "agent": _agent_brief(agent) if agent else None,
                }
            )
        evals_by_position[pos.id] = evals
        pos_people = []
        for person in people_by_position.get(pos.id, []):
            pos_people.append(
                {
                    "id": person.id,
                    "full_name": person.full_name,
                    "email": person.email,
                    "location": person.location,
                    "user_id": person.user_id,
                    "agents": [
                        {**_agent_brief(agent_by_id[l.agent_id]), "relation": l.relation}
                        for l in sorted(links_by_person.get(person.id, []), key=lambda l: (l.relation != "responsable", agent_by_id[l.agent_id].name))
                    ],
                }
            )
        pos_out.append(
            {
                "id": pos.id,
                "code": pos.code,
                "title": pos.title,
                "unit_id": pos.unit_id,
                "reports_to_id": pos.reports_to_id,
                "mission": pos.mission,
                "description": pos.description,
                "responsibilities": resp_out,
                "competencies": pos.competencies or [],
                "kpis": pos.kpis or [],
                "systems": pos.systems or [],
                "sort_order": pos.sort_order,
                "people": pos_people,
                "vacante": not pos_people,
                "metrics": aggregate(evals),
            }
        )

    descendants = _unit_descendants(units)
    positions_by_unit: dict[Optional[str], list[str]] = defaultdict(list)
    for pos in positions:
        positions_by_unit[pos.unit_id].append(pos.id)
    units_out = []
    for u in units:
        pos_ids = [pid for uid in descendants[u.id] for pid in positions_by_unit.get(uid, [])]
        evals = [e for pid in pos_ids for e in evals_by_position.get(pid, [])]
        head_count = sum(len(people_by_position.get(pid, [])) for pid in pos_ids)
        dw_ids = {
            l.agent_id
            for pid in pos_ids
            for person in people_by_position.get(pid, [])
            for l in links_by_person.get(person.id, [])
        }
        units_out.append(
            {
                "id": u.id,
                "slug": u.slug,
                "name": u.name,
                "kind": u.kind,
                "parent_id": u.parent_id,
                "description": u.description,
                "sort_order": u.sort_order,
                "personas": head_count,
                "digital_workers": len(dw_ids),
                "metrics": aggregate(evals),
            }
        )

    all_evals = [e for evs in evals_by_position.values() for e in evs]
    agents_out = [
        {**_agent_brief(a), "people": people_by_agent.get(a.id, [])} for a in agents
    ]
    return {
        "units": units_out,
        "positions": pos_out,
        "agents": agents_out,
        "totals": {
            "unidades": len(units),
            "puestos": len(positions),
            "personas": len(people),
            "vacantes": sum(1 for p in pos_out if p["vacante"]),
            "digital_workers": len(agents),
            "dw_asignados": sum(1 for a in agents_out if any(x["relation"] == "responsable" for x in a["people"])),
        },
        "metrics": aggregate(all_evals),
        "alerts": chart_alerts(pos_out, agents_out),
    }


def chart_alerts(positions: list[dict[str, Any]], agents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    for a in agents:
        if not any(p["relation"] == "responsable" for p in a["people"]):
            alerts.append(
                {
                    "level": "error",
                    "rule": "cwm_r1",
                    "title": f"{a['name']} no tiene responsable humano",
                    "detail": "CWM regla 1: todo digital worker tiene una persona responsable con nombre. Sin ella no se despliega.",
                    "ref": {"type": "agent", "id": a["id"]},
                }
            )
    for p in positions:
        if p["vacante"]:
            alerts.append(
                {
                    "level": "warning",
                    "rule": "vacante",
                    "title": f"{p['title']}: puesto sin persona asignada",
                    "detail": "Un puesto vacante no puede ser responsable de digital workers.",
                    "ref": {"type": "position", "id": p["id"]},
                }
            )
        if not p["responsibilities"]:
            alerts.append(
                {
                    "level": "info",
                    "rule": "sin_jd",
                    "title": f"{p['title']}: sin responsabilidades descritas",
                    "detail": "Sin job description no hay nada que traducir a digital workers.",
                    "ref": {"type": "position", "id": p["id"]},
                }
            )
        for r in p["responsibilities"]:
            if r["needs_dw"]:
                alerts.append(
                    {
                        "level": "gap",
                        "rule": "dw_por_construir",
                        "title": f"Digital worker por construir · {p['title']}",
                        "detail": r.get("text") or "",
                        "ref": {"type": "position", "id": p["id"]},
                    }
                )
    return alerts


# ─────────────────────────── CRUD organización ───────────────────────────


def _unique_or_400(db: Session, model, field, value, exclude_id: Optional[str], label: str) -> None:
    q = db.query(model).filter(field == value)
    if exclude_id:
        q = q.filter(model.id != exclude_id)
    if q.first():
        raise HTTPException(status_code=400, detail=f"Ya existe {label} «{value}»")


def _check_unit_parent(db: Session, unit_id: Optional[str], parent_id: Optional[str]) -> None:
    if not parent_id:
        return
    _get_or_404(db, OrgUnit, parent_id, "Unidad padre")
    cursor = parent_id
    seen: set[str] = set()
    while cursor:
        if cursor == unit_id:
            raise HTTPException(status_code=400, detail="La unidad no puede colgar de sí misma ni de una hija suya")
        if cursor in seen:
            break
        seen.add(cursor)
        parent = db.get(OrgUnit, cursor)
        cursor = parent.parent_id if parent else None


def _check_reports_to(db: Session, position_id: Optional[str], reports_to_id: Optional[str]) -> None:
    if not reports_to_id:
        return
    _get_or_404(db, OrgPosition, reports_to_id, "Puesto superior")
    cursor = reports_to_id
    seen: set[str] = set()
    while cursor:
        if cursor == position_id:
            raise HTTPException(status_code=400, detail="Un puesto no puede depender de sí mismo ni de un subordinado")
        if cursor in seen:
            break
        seen.add(cursor)
        sup = db.get(OrgPosition, cursor)
        cursor = sup.reports_to_id if sup else None


def create_unit(db: Session, data: dict[str, Any]) -> OrgUnit:
    _unique_or_400(db, OrgUnit, OrgUnit.slug, data["slug"], None, "una unidad")
    _check_unit_parent(db, None, data.get("parent_id"))
    unit = OrgUnit(**data)
    db.add(unit)
    db.commit()
    db.refresh(unit)
    return unit


def update_unit(db: Session, unit_id: str, data: dict[str, Any]) -> OrgUnit:
    unit = _get_or_404(db, OrgUnit, unit_id, "Unidad")
    if "parent_id" in data:
        _check_unit_parent(db, unit.id, data["parent_id"])
    for k, v in data.items():
        setattr(unit, k, v)
    db.commit()
    db.refresh(unit)
    return unit


def delete_unit(db: Session, unit_id: str) -> None:
    unit = _get_or_404(db, OrgUnit, unit_id, "Unidad")
    if db.query(OrgUnit).filter(OrgUnit.parent_id == unit.id).first():
        raise HTTPException(status_code=400, detail="La unidad tiene unidades dependientes")
    if db.query(OrgPosition).filter(OrgPosition.unit_id == unit.id).first():
        raise HTTPException(status_code=400, detail="La unidad tiene puestos: muévelos antes de borrarla")
    db.query(OrgProcess).filter(OrgProcess.unit_id == unit.id).update({"unit_id": None})
    db.delete(unit)
    db.commit()


def _normalize_responsibilities(db: Session, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    _check_agent_ids(db, (i.get("agent_id") for i in items))
    out = []
    for item in items:
        item = dict(item)
        item["id"] = item.get("id") or uuid.uuid4().hex[:12]
        item["text"] = item["text"].strip()
        out.append(item)
    return out


def _clean_str_list(values: list[str]) -> list[str]:
    return [v.strip() for v in values if v and v.strip()]


def create_position(db: Session, data: dict[str, Any]) -> OrgPosition:
    data["code"] = data["code"].strip().upper()
    _unique_or_400(db, OrgPosition, OrgPosition.code, data["code"], None, "un puesto con código")
    if data.get("unit_id"):
        _get_or_404(db, OrgUnit, data["unit_id"], "Unidad")
    _check_reports_to(db, None, data.get("reports_to_id"))
    data["responsibilities"] = _normalize_responsibilities(db, data.get("responsibilities") or [])
    for key in ("competencies", "kpis", "systems"):
        data[key] = _clean_str_list(data.get(key) or [])
    pos = OrgPosition(**data)
    db.add(pos)
    db.commit()
    db.refresh(pos)
    return pos


def update_position(db: Session, position_id: str, data: dict[str, Any]) -> OrgPosition:
    pos = _get_or_404(db, OrgPosition, position_id, "Puesto")
    if "code" in data and data["code"]:
        data["code"] = data["code"].strip().upper()
        _unique_or_400(db, OrgPosition, OrgPosition.code, data["code"], pos.id, "un puesto con código")
    if data.get("unit_id"):
        _get_or_404(db, OrgUnit, data["unit_id"], "Unidad")
    if "reports_to_id" in data:
        _check_reports_to(db, pos.id, data["reports_to_id"])
    if "responsibilities" in data and data["responsibilities"] is not None:
        data["responsibilities"] = _normalize_responsibilities(db, data["responsibilities"])
    for key in ("competencies", "kpis", "systems"):
        if key in data and data[key] is not None:
            data[key] = _clean_str_list(data[key])
    for k, v in data.items():
        setattr(pos, k, v)
    db.commit()
    db.refresh(pos)
    return pos


def delete_position(db: Session, position_id: str) -> None:
    pos = _get_or_404(db, OrgPosition, position_id, "Puesto")
    db.query(OrgPosition).filter(OrgPosition.reports_to_id == pos.id).update({"reports_to_id": pos.reports_to_id})
    db.query(OrgPerson).filter(OrgPerson.position_id == pos.id).update({"position_id": None})
    db.query(OrgProcess).filter(OrgProcess.owner_position_id == pos.id).update({"owner_position_id": None})
    db.delete(pos)
    db.commit()


def _set_person_agents(db: Session, person: OrgPerson, links: list[dict[str, Any]]) -> None:
    _check_agent_ids(db, (l["agent_id"] for l in links))
    seen: dict[str, str] = {}
    for l in links:
        # Si llega dos veces, gana «responsable».
        if seen.get(l["agent_id"]) != "responsable":
            seen[l["agent_id"]] = l.get("relation") or "responsable"
    person.agent_links = [OrgPersonAgent(agent_id=aid, relation=rel) for aid, rel in seen.items()]


def create_person(db: Session, data: dict[str, Any]) -> OrgPerson:
    links = data.pop("agents", []) or []
    if data.get("position_id"):
        _get_or_404(db, OrgPosition, data["position_id"], "Puesto")
    person = OrgPerson(**data)
    db.add(person)
    db.flush()
    _set_person_agents(db, person, links)
    db.commit()
    db.refresh(person)
    return person


def update_person(db: Session, person_id: str, data: dict[str, Any]) -> OrgPerson:
    person = _get_or_404(db, OrgPerson, person_id, "Persona")
    links = data.pop("agents", None)
    if data.get("position_id"):
        _get_or_404(db, OrgPosition, data["position_id"], "Puesto")
    for k, v in data.items():
        setattr(person, k, v)
    if links is not None:
        _set_person_agents(db, person, links)
    db.commit()
    db.refresh(person)
    return person


def delete_person(db: Session, person_id: str) -> None:
    person = _get_or_404(db, OrgPerson, person_id, "Persona")
    db.delete(person)
    db.commit()


# ─────────────────────────── procesos ───────────────────────────


def _edges(steps: list[OrgProcessStep]) -> list[dict[str, Any]]:
    keys = {s.key for s in steps}
    edges: list[dict[str, Any]] = []
    for i, s in enumerate(steps):
        links = s.next or []
        if links:
            for l in links:
                if l.get("to") in keys:
                    edges.append({"from": s.key, "to": l["to"], "label": l.get("label")})
        elif s.kind != "fin" and i + 1 < len(steps):
            edges.append({"from": s.key, "to": steps[i + 1].key, "label": None})
    return edges


def serialize_process(
    db: Session,
    proc: OrgProcess,
    *,
    agents: Optional[dict[str, Agent]] = None,
    positions: Optional[dict[str, OrgPosition]] = None,
    include_steps: bool = True,
) -> dict[str, Any]:
    if agents is None:
        agents = {a.id: a for a in _active_agents(db)}
    if positions is None:
        positions = {p.id: p for p in db.query(OrgPosition).all()}
    skill_names = _skill_names(db) if include_steps else {}
    steps = list(proc.steps)
    lanes = proc.lanes or []
    lane_by_key = {l["key"]: l for l in lanes}

    steps_out = []
    evals = []
    for s in steps:
        ev = _step_eval(s, lane_by_key)
        if ev:
            evals.append(ev)
        agent = agents.get(_step_agent_id(s, lane_by_key) or "")
        steps_out.append(
            {
                "id": s.id,
                "key": s.key,
                "name": s.name,
                "kind": s.kind,
                "lane_key": s.lane_key,
                "description": s.description,
                "dara": s.dara,
                "current_level": s.current_level,
                "target_level": s.target_level,
                "agent_id": s.agent_id,
                "agent": _agent_brief(agent) if agent else None,
                "agent_from_lane": bool(agent) and not s.agent_id,
                "tools": s.tools or [],
                "skills": [{"slug": k, "name": skill_names.get(k, k), "del_agente": k in _agent_skill_slugs(agent)}
                           for k in (s.skills or [])],
                "agent_skills": [{"slug": sk.slug, "name": sk.name} for sk in (agent.skills if agent else [])],
                "sla": s.sla,
                "duration_min": s.duration_min,
                "next": s.next or [],
                "eval": ev,
            }
        )

    edges = _edges(steps)
    step_by_key = {s.key: s for s in steps}
    handoffs = 0
    human_agent = 0
    for e in edges:
        a = step_by_key[e["from"]].lane_key
        b = step_by_key[e["to"]].lane_key
        if a != b:
            handoffs += 1
            kinds = {lane_by_key.get(a or "", {}).get("kind"), lane_by_key.get(b or "", {}).get("kind")}
            if kinds == {"humano", "agente"}:
                human_agent += 1

    owner = positions.get(proc.owner_position_id or "")
    lanes_out = []
    for l in lanes:
        extra: dict[str, Any] = {}
        if l.get("agent_id") and l["agent_id"] in agents:
            extra["agent"] = _agent_brief(agents[l["agent_id"]])
        if l.get("position_id") and l["position_id"] in positions:
            extra["position_title"] = positions[l["position_id"]].title
        lanes_out.append({**l, **extra})

    out: dict[str, Any] = {
        "id": proc.id,
        "code": proc.code,
        "name": proc.name,
        "unit_id": proc.unit_id,
        "owner_position_id": proc.owner_position_id,
        "owner_title": owner.title if owner else None,
        "trigger": proc.trigger,
        "description": proc.description,
        "frequency": proc.frequency,
        "volume_month": proc.volume_month,
        "status": proc.status,
        "lanes": lanes_out,
        "metrics": aggregate(evals),
        "flow": {
            "pasos": len(steps),
            "esperas": sum(1 for s in steps if s.kind == "espera"),
            "aprobaciones": sum(1 for s in steps if s.kind == "aprobacion"),
            "decisiones": sum(1 for s in steps if s.kind == "decision"),
            "traspasos": handoffs,
            "traspasos_humano_agente": human_agent,
        },
        "alerts": process_alerts(proc, steps, lanes, evals),
        "tracking": _tracking_summary(proc.tracking),
    }
    if include_steps:
        out["steps"] = steps_out
        out["edges"] = edges
    return out


def process_alerts(
    proc: OrgProcess,
    steps: list[OrgProcessStep],
    lanes: list[dict[str, Any]],
    evals: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    lane_by_key = {l["key"]: l for l in lanes}
    ref = {"type": "process", "id": proc.id}
    if not proc.owner_position_id:
        alerts.append(
            {"level": "warning", "rule": "sin_dueno", "title": f"{proc.name}: sin dueño de proceso", "detail": "Cada proceso necesita un puesto responsable.", "ref": ref}
        )
    for s in steps:
        lane = lane_by_key.get(s.lane_key or "")
        if not lane and s.kind not in FLOW_KINDS:
            alerts.append(
                {"level": "warning", "rule": "sin_carril", "title": f"{proc.code} · {s.name}: sin carril", "detail": "Asigna quién ejecuta el paso.", "ref": ref}
            )
        if s.kind == "aprobacion" and lane and lane.get("kind") == "agente":
            alerts.append(
                {
                    "level": "error",
                    "rule": "cwm_aprobacion_humana",
                    "title": f"{proc.code} · {s.name}: aprobación en carril de agente",
                    "detail": "Las aprobaciones las da una persona. El agente puede preparar y proponer, no decidir.",
                    "ref": ref,
                }
            )
        if s.dara == "delegar" and s.target_level >= DW_LEVEL and not _step_agent_id(s, lane_by_key) and s.kind not in FLOW_KINDS:
            alerts.append(
                {"level": "gap", "rule": "dw_por_construir", "title": f"Digital worker por construir · {proc.code}", "detail": s.name, "ref": ref}
            )
        keys = {x.key for x in steps}
        for l in s.next or []:
            if l.get("to") not in keys:
                alerts.append(
                    {"level": "warning", "rule": "enlace_roto", "title": f"{proc.code} · {s.name}: enlace a «{l.get('to')}» inexistente", "detail": "", "ref": ref}
                )
    classified = [e for e in evals if e["dara"]]
    if len(classified) >= DARA_HONESTY_MIN_ITEMS:
        rethink = sum(1 for e in classified if e["dara"] in ("redisenar", "abandonar"))
        if rethink / len(classified) < DARA_HONESTY_RATIO:
            alerts.append(
                {
                    "level": "info",
                    "rule": "cwm_dara_honestidad",
                    "title": f"{proc.code}: menos del 10 % de pasos a rediseñar o abandonar",
                    "detail": "CWM §16: si casi nada se rediseña ni se abandona, el inventario no se ha hecho con honestidad.",
                    "ref": ref,
                }
            )
    return alerts


def _skill_names(db: Session) -> dict[str, str]:
    from app.models.skill import Skill

    return {sk.slug: sk.name for sk in db.query(Skill).all()}


def _agent_skill_slugs(agent: Optional[Agent]) -> set[str]:
    return {sk.slug for sk in (agent.skills if agent else [])}


def _tracking_summary(tracking: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Lo que la consola necesita saber del seguimiento (sin exponer argumentos internos)."""
    if not tracking or not (tracking.get("fuente") or {}).get("tool"):
        return None
    f = tracking["fuente"]
    return {"fuente": f"{f.get('mcp')} · {f.get('tool')}", "estados": list((tracking.get("estados") or {}).keys()),
            "id": tracking.get("id"), "estado": tracking.get("estado")}


def list_processes(db: Session) -> list[dict[str, Any]]:
    agents = {a.id: a for a in _active_agents(db)}
    positions = {p.id: p for p in db.query(OrgPosition).all()}
    procs = db.query(OrgProcess).order_by(OrgProcess.sort_order, OrgProcess.code).all()
    return [serialize_process(db, p, agents=agents, positions=positions, include_steps=False) for p in procs]


def get_process(db: Session, process_id: str) -> dict[str, Any]:
    proc = _get_or_404(db, OrgProcess, process_id, "Proceso")
    return serialize_process(db, proc)


def _validate_process(db: Session, data: dict[str, Any]) -> None:
    lanes = data.get("lanes") or []
    lane_keys = [l["key"] for l in lanes]
    if len(lane_keys) != len(set(lane_keys)):
        raise HTTPException(status_code=400, detail="Hay carriles con la misma clave")
    steps = data.get("steps") or []
    step_keys = [s["key"] for s in steps]
    if len(step_keys) != len(set(step_keys)):
        raise HTTPException(status_code=400, detail="Hay pasos con la misma clave")
    for s in steps:
        if s.get("lane_key") and s["lane_key"] not in lane_keys:
            raise HTTPException(status_code=400, detail=f"El paso «{s['name']}» usa un carril inexistente")
        for l in s.get("next") or []:
            if l["to"] not in step_keys:
                raise HTTPException(status_code=400, detail=f"El paso «{s['name']}» enlaza con «{l['to']}», que no existe")
    _check_agent_ids(db, [s.get("agent_id") for s in steps] + [l.get("agent_id") for l in lanes])
    for l in lanes:
        if l.get("position_id"):
            _get_or_404(db, OrgPosition, l["position_id"], "Puesto del carril")
    if data.get("unit_id"):
        _get_or_404(db, OrgUnit, data["unit_id"], "Unidad")
    if data.get("owner_position_id"):
        _get_or_404(db, OrgPosition, data["owner_position_id"], "Puesto dueño")


def _apply_process(proc: OrgProcess, data: dict[str, Any]) -> None:
    steps = data.pop("steps", []) or []
    if data.get("tracking") is None:
        data.pop("tracking", None)  # el editor no lo envía: se conserva
    elif not data["tracking"]:
        data["tracking"] = None
    prev_skills = {s.key: s.skills for s in (proc.steps or [])}
    for k, v in data.items():
        setattr(proc, k, v)
    proc.steps = [
        OrgProcessStep(
            position=i,
            key=s["key"],
            name=s["name"].strip(),
            kind=s.get("kind") or "tarea",
            lane_key=s.get("lane_key"),
            description=s.get("description"),
            dara=s.get("dara"),
            current_level=s.get("current_level", 0),
            target_level=s.get("target_level", 0),
            agent_id=s.get("agent_id"),
            tools=_clean_str_list(s.get("tools") or []),
            skills=(_clean_str_list(s["skills"]) if s.get("skills") is not None else prev_skills.get(s["key"])),
            sla=s.get("sla"),
            duration_min=s.get("duration_min"),
            next=s.get("next") or [],
        )
        for i, s in enumerate(steps)
    ]


def create_process(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    data["code"] = data["code"].strip().upper()
    _unique_or_400(db, OrgProcess, OrgProcess.code, data["code"], None, "un proceso con código")
    _validate_process(db, data)
    proc = OrgProcess()
    _apply_process(proc, data)
    db.add(proc)
    db.commit()
    db.refresh(proc)
    return serialize_process(db, proc)


def update_process(db: Session, process_id: str, data: dict[str, Any]) -> dict[str, Any]:
    proc = _get_or_404(db, OrgProcess, process_id, "Proceso")
    data["code"] = data["code"].strip().upper()
    _unique_or_400(db, OrgProcess, OrgProcess.code, data["code"], proc.id, "un proceso con código")
    _validate_process(db, data)
    _apply_process(proc, data)
    db.commit()
    db.refresh(proc)
    return serialize_process(db, proc)


def delete_process(db: Session, process_id: str) -> None:
    proc = _get_or_404(db, OrgProcess, process_id, "Proceso")
    db.delete(proc)
    db.commit()


# ─────────────────────────── visión global ───────────────────────────


def build_overview(db: Session) -> dict[str, Any]:
    chart = build_chart(db)
    processes = list_processes(db)
    proc_objs = db.query(OrgProcess).all()
    step_evals = [
        e
        for p in proc_objs
        for s in p.steps
        if (e := _step_eval(s, {l["key"]: l for l in (p.lanes or [])}))
    ]
    resp_evals = [
        r for pos in chart["positions"] for r in pos["responsibilities"]
    ]
    return {
        "totals": chart["totals"],
        "puestos": chart["metrics"],
        "procesos": aggregate(step_evals),
        "global": aggregate([*resp_evals, *step_evals]),
        "por_unidad": [
            {"id": u["id"], "name": u["name"], "kind": u["kind"], "parent_id": u["parent_id"], "metrics": u["metrics"], "personas": u["personas"], "digital_workers": u["digital_workers"]}
            for u in chart["units"]
        ],
        "por_proceso": [
            {"id": p["id"], "code": p["code"], "name": p["name"], "metrics": p["metrics"], "flow": p["flow"]}
            for p in processes
        ],
        "alerts": chart["alerts"] + [a for p in processes for a in p["alerts"]],
    }
