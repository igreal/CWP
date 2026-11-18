"""Herramientas internas de orquestación que ven los agentes: delegar, entregar y consultar.

- ``delegar_trabajo``: encarga una parte a otro puesto (agente o persona). Dentro de un
  expediente crea un paso hijo; fuera de él abre un expediente nuevo a nombre de la persona
  de la consulta.
- ``entregar_resultado``: cierra el encargo actual (o lo deja en revisión de la persona responsable).
- ``consultar_expediente``: estado, pasos y resultados del expediente en curso.

El contexto (qué expediente y qué paso) se deduce de la conversación: el modelo no lo elige.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.case import STEP_RUNNING, STEP_TERMINAL, Case, CaseStep

logger = get_logger(__name__)

T_DELEGAR = "delegar_trabajo"
T_ENTREGAR = "entregar_resultado"
T_CONSULTAR = "consultar_expediente"
CASE_TOOL_NAMES = frozenset({T_DELEGAR, T_ENTREGAR, T_CONSULTAR})


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def orchestration_enabled(agent: Agent) -> bool:
    tc = agent.trigger_config if isinstance(agent.trigger_config, dict) else {}
    orq = tc.get("orquestacion") if isinstance(tc.get("orquestacion"), dict) else {}
    return orq.get("activa", True) is not False


def current_step(db: Session, session_id: Optional[str]) -> Optional[CaseStep]:
    if not session_id:
        return None
    return (
        db.query(CaseStep)
        .filter(CaseStep.session_id == session_id)
        .order_by(CaseStep.updated_at.desc())
        .first()
    )


def build_case_tool_schemas(in_case: bool) -> list[dict[str, Any]]:
    tools = [
        {
            "type": "function",
            "function": {
                "name": T_DELEGAR,
                "description": (
                    "Encarga una parte del trabajo a otro puesto de la organización (un agente o un puesto "
                    "humano del organigrama). El encargo queda en el expediente y su resultado te llegará "
                    "cuando esté hecho: después de delegar, termina tu turno."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "destino": {"type": "string", "description": "Código del puesto o agente (p. ej. DW-03 o HUM-05)."},
                        "tarea": {"type": "string", "description": "Qué tiene que hacer, con los datos necesarios."},
                        "entregable": {"type": "string", "description": "Qué debe devolver exactamente."},
                        "titulo": {"type": "string", "description": "Solo si no hay expediente: título breve del nuevo expediente."},
                    },
                    "required": ["destino", "tarea", "entregable"],
                },
            },
        }
    ]
    if in_case:
        tools += [
            {
                "type": "function",
                "function": {
                    "name": T_ENTREGAR,
                    "description": (
                        "Entrega el resultado del encargo actual del expediente. Si no has podido hacerlo, "
                        "usa completado=false y explica el motivo."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "resultado": {"type": "string", "description": "El entregable o el resumen de lo hecho."},
                            "completado": {"type": "boolean", "description": "false si no se pudo completar."},
                        },
                        "required": ["resultado"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": T_CONSULTAR,
                    "description": "Estado del expediente en curso: encargos, quién los tiene y sus resultados.",
                    "parameters": {"type": "object", "properties": {}},
                },
            },
        ]
    return tools


def case_prompt_section(db: Session, agent: Agent, step: Optional[CaseStep]) -> str:
    from app.services.case_service import directory

    dests = [d for d in directory(db) if not (d["tipo"] == "agente" and d["ref"] == agent.slug)]
    lines = []
    for d in dests[:60]:
        if d["tipo"] == "agente":
            lines.append(f"- {d['codigo']} · {d['nombre']} (agente)")
        else:
            quien = ", ".join(d.get("personas") or []) or "sin persona asignada"
            lines.append(f"- {d['codigo']} · {d['nombre']} (persona: {quien})")
    head = "## Trabajo en equipo\n"
    if step is not None:
        head += (
            "Estás atendiendo un encargo de un expediente. Si una parte corresponde a otro puesto, delégala con "
            f"`{T_DELEGAR}` y termina el turno; cuando tengas el entregable, llama a `{T_ENTREGAR}`. "
            "No inventes resultados de otros puestos.\n"
        )
    else:
        head += (
            f"Si la petición necesita trabajo de otro puesto, puedes abrir un expediente con `{T_DELEGAR}`: "
            "la persona que te consulta será su responsable.\n"
        )
    return head + "Puestos disponibles:\n" + "\n".join(lines)


def execute_case_tool(db: Session, name: str, args: dict[str, Any], *, agent: Agent, user: Any,
                      session_id: Optional[str]) -> str:
    from app.services import case_service as CS

    step = current_step(db, session_id)
    try:
        if name == T_DELEGAR:
            destino = str(args.get("destino") or "")
            tarea = str(args.get("tarea") or "").strip()
            entregable = str(args.get("entregable") or "").strip() or None
            if not tarea:
                return _json({"ok": False, "error": "Falta la tarea"})
            if step is not None and step.status == STEP_RUNNING:
                case = db.get(Case, step.case_id)
                child = CS.add_step(db, case, step, destino, tarea, entregable, requested_by_agent=agent)
                db.commit()
                return _json({"ok": True, "expediente": case.code, "encargo": str(child.id),
                              "destino": child.assignee_label,
                              "siguiente": "Termina tu turno: retomarás el expediente con el resultado."})
            titulo = str(args.get("titulo") or tarea)[:120]
            case = CS.create_case(db, title=titulo, destination=destino, request=tarea, expected=entregable,
                                  owner_user=user, created_by_agent=agent, origin_kind="agente",
                                  origin_ref=f"consulta {session_id}" if session_id else None)
            db.commit()
            return _json({"ok": True, "expediente": case.code, "destino": CS._steps(db, case)[0].assignee_label,
                          "siguiente": "Expediente abierto. Informa a la persona del código del expediente."})
        if name == T_ENTREGAR:
            if step is None or step.status != STEP_RUNNING:
                return _json({"ok": False, "error": "No estás atendiendo ningún encargo de expediente"})
            abiertos = db.query(CaseStep).filter(CaseStep.parent_step_id == step.id).all()
            if any(k.status not in STEP_TERMINAL for k in abiertos):
                return _json({"ok": False, "error": "Aún hay encargos delegados sin terminar; espera sus resultados"})
            ok = args.get("completado", True) is not False
            CS.complete_step(db, step, str(args.get("resultado") or ""), ok=ok, agent=agent)
            db.commit()
            estado = "en revisión de la persona responsable" if step.status == "en_revision" else step.status
            return _json({"ok": True, "estado": estado})
        if name == T_CONSULTAR:
            if step is None:
                return _json({"ok": False, "error": "Esta conversación no pertenece a un expediente"})
            case = db.get(Case, step.case_id)
            data = CS.case_out(db, case, full=True)
            data.pop("eventos", None)
            return _json({"ok": True, **data})
    except CS.CaseError as exc:
        db.rollback()
        return _json({"ok": False, "error": str(exc)})
    return _json({"ok": False, "error": f"Herramienta desconocida: {name}"})
