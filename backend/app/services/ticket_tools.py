"""Tools internas de tickets que ven los agentes (chat, ciclos y bus).

- Lectura: ``ticket_buscar``, ``ticket_ver``, ``ticket_mis_pendientes``.
- Escritura gobernada: ``ticket_crear``, ``ticket_comentar``, ``ticket_transicionar``,
  ``ticket_asignar``.

El agente se identifica por sí mismo (``agent``); la persona que consulta, por ``user``.
Asignar un ticket a otro agente le publica una instrucción en su bus.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.ticket import TICKET_PRIORITIES, TICKET_TYPES
from app.models.user import User
from app.services import ticket_service as TS

logger = get_logger(__name__)

T_BUSCAR = "ticket_buscar"
T_VER = "ticket_ver"
T_MIS = "ticket_mis_pendientes"
T_CREAR = "ticket_crear"
T_COMENTAR = "ticket_comentar"
T_TRANSICIONAR = "ticket_transicionar"
T_ASIGNAR = "ticket_asignar"
READ_TOOLS = frozenset({T_BUSCAR, T_VER, T_MIS})
WRITE_TOOLS = frozenset({T_CREAR, T_COMENTAR, T_TRANSICIONAR, T_ASIGNAR})
TICKET_TOOL_NAMES = READ_TOOLS | WRITE_TOOLS


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _err(msg: str) -> str:
    return _json({"ok": False, "error": msg})


def tickets_enabled(agent: Agent) -> bool:
    tc = agent.trigger_config if isinstance(agent.trigger_config, dict) else {}
    cfg = tc.get("tickets") if isinstance(tc.get("tickets"), dict) else {}
    return cfg.get("activa", True) is not False


def build_ticket_tool_schemas(agent: Agent) -> list[dict[str, Any]]:
    if not tickets_enabled(agent):
        return []
    return [
        {
            "type": "function",
            "function": {
                "name": T_BUSCAR,
                "description": (
                    "Busca tickets del sistema de seguimiento (tipo Jira interno). Filtra por proyecto, "
                    "estado, texto libre o «mios=true» para ver solo los tuyos."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "proyecto": {"type": "string", "description": "Clave del proyecto (p. ej. SOP)."},
                        "estado": {"type": "string", "description": "Estado del workflow (p. ej. pendiente, en_curso)."},
                        "texto": {"type": "string", "description": "Texto a buscar en código, título y descripción."},
                        "mios": {"type": "boolean", "description": "true = solo tickets asignados a ti."},
                        "limite": {"type": "integer", "description": "Máximo de resultados (por defecto 20)."},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": T_VER,
                "description": "Detalle completo de un ticket: campos, comentarios e historial.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "codigo": {"type": "string", "description": "Código del ticket (p. ej. SOP-12) o su id."},
                    },
                    "required": ["codigo"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": T_MIS,
                "description": "Tu cola de trabajo: tickets abiertos asignados a ti, ordenados por prioridad.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": T_CREAR,
                "description": (
                    "Abre un ticket nuevo en un proyecto. Puedes asignarlo a una persona (email), a un agente "
                    "(«agente:slug») o dejarlo en la cola del equipo."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "proyecto": {"type": "string", "description": "Clave del proyecto (p. ej. SOP)."},
                        "titulo": {"type": "string", "description": "Resumen breve del trabajo o la incidencia."},
                        "descripcion": {"type": "string", "description": "Detalle, contexto y criterios de aceptación."},
                        "tipo": {"type": "string", "enum": list(TICKET_TYPES),
                                 "description": "tarea · incidencia · historia · epica · bug."},
                        "prioridad": {"type": "string", "enum": list(TICKET_PRIORITIES)},
                        "asignado": {"type": "string", "description": "«agente:slug», email de persona o vacío = sin asignar."},
                        "categoria": {"type": "string", "description": "Categoría del catálogo del proyecto."},
                        "servicio": {"type": "string", "description": "Servicio afectado (catálogo)."},
                        "canal": {"type": "string", "description": "Canal de entrada: consola · correo · telefono · monitorizacion · agente · api."},
                        "impacto": {"type": "string", "description": "alto · medio · bajo."},
                        "urgencia": {"type": "string", "description": "alta · media · baja."},
                        "cliente": {"type": "string", "description": "Cliente o sociedad a la que se imputa."},
                        "proveedor": {"type": "string", "description": "Proveedor relacionado."},
                        "centro_coste": {"type": "string", "description": "Centro de coste para chargeback."},
                    },
                    "required": ["proyecto", "titulo"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": T_COMENTAR,
                "description": "Deja un comentario en un ticket (avance, duda o resultado).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "codigo": {"type": "string", "description": "Código del ticket."},
                        "comentario": {"type": "string", "description": "Texto del comentario."},
                        "interna": {"type": "boolean", "description": "true = nota interna (no cuenta como respuesta pública)."},
                    },
                    "required": ["codigo", "comentario"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": T_TRANSICIONAR,
                "description": (
                    "Mueve un ticket a otro estado del workflow de su proyecto "
                    "(p. ej. en_curso, en_espera, resuelto). Valida la transición. Para RESOLVER hay que "
                    "pasar «resolucion» (código del catálogo: solucionado, workaround, duplicado…); "
                    "para REABRIR un ticket resuelto/cerrado hay que pasar «motivo» catalogado "
                    "(no_resuelto, regresion, incompleto, nueva_informacion)."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "codigo": {"type": "string", "description": "Código del ticket."},
                        "estado": {"type": "string", "description": "Estado destino."},
                        "nota": {"type": "string", "description": "Nota que queda en el historial."},
                        "resolucion": {"type": "string", "description": "Código de resolución (obligatorio al resolver)."},
                        "causa": {"type": "string", "description": "Causa raíz catalogada (opcional)."},
                        "motivo": {"type": "string", "description": "Motivo de reapertura (obligatorio al reabrir)."},
                        "modo": {"type": "string", "enum": ["continuar", "reiniciar"],
                                 "description": "Al reabrir: continuar o reiniciar el reloj de resolución."},
                    },
                    "required": ["codigo", "estado"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": T_ASIGNAR,
                "description": (
                    "Asigna un ticket a una persona (email), a otro agente («agente:slug», recibe una "
                    "instrucción en su bus) o déjalo sin asignar («nadie»)."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "codigo": {"type": "string", "description": "Código del ticket."},
                        "destino": {"type": "string", "description": "Email de persona, «agente:slug» o «nadie»."},
                    },
                    "required": ["codigo", "destino"],
                },
            },
        },
    ]


def ticket_prompt_section(db: Session, agent: Agent) -> str:
    """Proyectos y cola propia para el prompt: poco texto, solo lo accionable."""
    try:
        projects = db.query(TS.TicketProject).filter(TS.TicketProject.active.is_(True)).all()
    except Exception:  # noqa: BLE001 — tabla aún no migrada
        return ""
    if not projects:
        return ""
    lines = ["## Tickets", "Puedes trabajar con el sistema de tickets interno (proyectos: "
             + ", ".join(f"{p.key} = {p.name}" for p in projects) + ").",
             "Lee con ticket_buscar / ticket_ver / ticket_mis_pendientes; actúa con ticket_crear, "
             "ticket_comentar, ticket_transicionar y ticket_asignar. Los mensajes del bus con "
             "asunto «Ticket XXX-n» son tickets asignados a ti."]
    try:
        mine = TS.list_tickets(db, assignee_agent_id=str(agent.id), scope="abiertos", limit=10)
        if mine:
            lines.append("Tus tickets abiertos: " + ", ".join(f"{t.code} ({t.status})" for t in mine))
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(lines)


def _ticket_brief(db: Session, t) -> dict[str, Any]:
    return {
        "codigo": t.code, "titulo": t.title, "estado": t.status, "tipo": t.type,
        "prioridad": t.priority, "proyecto": t.project.key, "asignado": t.assignee_label or None,
        "actualizado": TS._iso(t.updated_at),
    }


def execute_ticket_tool(db: Session, name: str, args: dict[str, Any], *,
                        agent: Optional[Agent] = None, user: Optional[User] = None,
                        run: Any = None, session_id: str | None = None) -> str:
    actor_label = (agent.name if agent else None) or (user.display_name if user else "Sistema")
    actor_kind = "agente" if agent else "persona"
    try:
        if name == T_BUSCAR:
            project = TS.get_project(db, str(args.get("proyecto") or "")) if args.get("proyecto") else None
            tickets = TS.list_tickets(
                db, project=project, scope="todos", status=args.get("estado") or None,
                text=args.get("texto") or None,
                assignee_agent_id=str(agent.id) if (agent and args.get("mios")) else None,
                assignee_user_id=str(user.id) if (user and args.get("mios") and not agent) else None,
                limit=min(int(args.get("limite") or 20), 100),
            )
            return _json({"ok": True, "tickets": [_ticket_brief(db, t) for t in tickets],
                          "total": len(tickets)})
        if name == T_VER:
            t = TS.get_ticket(db, str(args.get("codigo") or ""))
            return _json({"ok": True, "ticket": TS.ticket_out(db, t, full=True)})
        if name == T_MIS:
            if agent is None:
                return _err("ticket_mis_pendientes solo aplica a agentes")
            tickets = TS.list_tickets(db, assignee_agent_id=str(agent.id), scope="abiertos", limit=50)
            prio = {"critica": 0, "alta": 1, "normal": 2, "baja": 3}
            tickets.sort(key=lambda t: prio.get(t.priority, 2))
            return _json({"ok": True, "tickets": [_ticket_brief(db, t) for t in tickets]})
        if name == T_CREAR:
            project = TS.get_project(db, str(args.get("proyecto") or ""))
            t = TS.create_ticket(
                db, project=project, title=str(args.get("titulo") or ""),
                description=args.get("descripcion"), type=str(args.get("tipo") or "tarea"),
                priority=str(args.get("prioridad") or "normal"),
                assignee=args.get("asignado") or None,
                reporter_agent=agent, reporter_user=user if agent is None else None,
                category=args.get("categoria"), service=args.get("servicio"),
                channel=args.get("canal"), impact=args.get("impacto"),
                urgency=args.get("urgencia"), client=args.get("cliente"),
                provider=args.get("proveedor"), cost_center=args.get("centro_coste"),
            )
            db.commit()
            return _json({"ok": True, "ticket": _ticket_brief(db, t)})
        if name == T_COMENTAR:
            t = TS.get_ticket(db, str(args.get("codigo") or ""))
            TS.comment(db, t, str(args.get("comentario") or ""), author_label=actor_label,
                       author_agent=agent, author_user=user if agent is None else None,
                       internal=bool(args.get("interna")))
            db.commit()
            return _json({"ok": True, "codigo": t.code})
        if name == T_TRANSICIONAR:
            t = TS.get_ticket(db, str(args.get("codigo") or ""))
            TS.transition(db, t, str(args.get("estado") or ""), actor_label=actor_label,
                          actor_kind=actor_kind, note=args.get("nota"),
                          resolucion=args.get("resolucion"), causa=args.get("causa"),
                          motivo=args.get("motivo"), reopen_mode=str(args.get("modo") or "continuar"))
            db.commit()
            return _json({"ok": True, "codigo": t.code, "estado": t.status})
        if name == T_ASIGNAR:
            t = TS.get_ticket(db, str(args.get("codigo") or ""))
            destino = str(args.get("destino") or "")
            TS.assign(db, t, None if destino.lower() in ("nadie", "ninguno", "sin asignar") else destino,
                      actor_label=actor_label, actor_kind=actor_kind)
            db.commit()
            return _json({"ok": True, "codigo": t.code, "asignado": t.assignee_label or None})
        return _err(f"Tool de tickets desconocida: {name}")
    except TS.TicketError as exc:
        db.rollback()
        return _err(str(exc))
    except Exception as exc:  # noqa: BLE001 — el modelo recibe el error y puede reintentar
        db.rollback()
        logger.warning("Tool de tickets falló", extra_data={"tool": name, "error": str(exc)})
        return _err(f"Error ejecutando {name}: {exc}")
