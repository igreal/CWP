"""CWP 3.2 · Herramientas internas de mensajería que ven los agentes (chat y ciclos).

- ``enviar_mensaje``: deja un mensaje en el bus para otro agente o para un canal.
- ``leer_mensajes``: consulta el tablón (mensajes recientes dirigidos a él o a sus canales).
- ``notificar_usuario``: aviso a una persona en su bandeja (aviso, problema, duda, fallo, terminado).

El contexto (quién envía, desde qué conversación, si está atendiendo un mensaje) lo pone el motor;
el modelo no lo elige.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.agent_bus import BusMessage

logger = get_logger(__name__)

T_ENVIAR = "enviar_mensaje"
T_LEER = "leer_mensajes"
T_NOTIFICAR = "notificar_usuario"
BUS_TOOL_NAMES = frozenset({T_ENVIAR, T_LEER, T_NOTIFICAR})


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def bus_enabled(agent: Agent) -> bool:
    tc = agent.trigger_config if isinstance(agent.trigger_config, dict) else {}
    cfg = tc.get("mensajeria") if isinstance(tc.get("mensajeria"), dict) else {}
    return cfg.get("activa", True) is not False


def build_bus_tool_schemas(agent: Agent) -> list[dict[str, Any]]:
    tools: list[dict[str, Any]] = []
    if bus_enabled(agent):
        tools += [
            {
                "type": "function",
                "function": {
                    "name": T_ENVIAR,
                    "description": (
                        "Deja un mensaje en el bus para otro agente (destino) o para un canal al que escuchan "
                        "varios agentes. Úsalo para pedir algo, informar o contestar a otro agente. El mensaje "
                        "es asíncrono: el destinatario lo atenderá en su turno y, si contesta, recibirás su "
                        "respuesta como un mensaje nuevo. Una persona supervisa el tráfico."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "destino": {"type": "string", "description": "Slug o código del agente destinatario. Para un agente de otro departamento: slug@departamento (requiere aprobación humana)."},
                            "canal": {"type": "string", "description": "Canal (sin #) si el mensaje es para todos los que lo escuchan."},
                            "mensaje": {"type": "string", "description": "Qué necesitas o qué informas, con los datos necesarios."},
                            "tipo": {"type": "string", "enum": ["instruccion", "pregunta", "respuesta", "aviso", "evento"],
                                     "description": "instruccion (haz algo), pregunta (necesito respuesta), respuesta, aviso o evento."},
                            "asunto": {"type": "string", "description": "Título corto."},
                            "datos": {"type": "object", "description": "Datos estructurados opcionales (ids, importes, rutas…)."},
                            "en_respuesta_a": {"type": "string", "description": "Código del mensaje al que contestas (MSG-000123). Sin destino, la respuesta vuelve a quien te escribió."},
                            "prioridad": {"type": "string", "enum": ["baja", "normal", "alta"]},
                        },
                        "required": ["mensaje"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": T_LEER,
                    "description": "Lee el tablón: mensajes recientes dirigidos a ti o a los canales que escuchas.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "canal": {"type": "string", "description": "Solo este canal."},
                            "hilo": {"type": "string", "description": "Solo este hilo (HIL-…)."},
                            "limite": {"type": "integer", "minimum": 1, "maximum": 30},
                        },
                    },
                },
            },
        ]
    tools.append(
        {
            "type": "function",
            "function": {
                "name": T_NOTIFICAR,
                "description": (
                    "Envía un aviso a la bandeja de la persona responsable: un problema, una duda que necesitas "
                    "que te resuelva, un fallo, o que has terminado una tarea. Si es una duda, marca "
                    "requiere_respuesta: la respuesta te llegará como mensaje."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "tipo": {"type": "string", "enum": ["aviso", "problema", "duda", "fallo", "terminado"]},
                        "titulo": {"type": "string", "description": "Una línea, lo esencial."},
                        "mensaje": {"type": "string", "description": "Detalle: qué pasa, qué has hecho y qué necesitas."},
                        "requiere_respuesta": {"type": "boolean"},
                    },
                    "required": ["tipo", "titulo", "mensaje"],
                },
            },
        }
    )
    return tools


def bus_prompt_section(db: Session, agent: Agent) -> str:
    from app.services import agent_bus as BUS

    if not bus_enabled(agent):
        return (
            "## Avisos a personas\n"
            f"Usa `{T_NOTIFICAR}` para avisar de problemas, dudas, fallos o de que has terminado."
        )
    chans = BUS.channels_for_agent(db, agent)
    from app.models.agent_bus import BusChannel

    all_chans = db.query(BusChannel).order_by(BusChannel.slug).limit(30).all()
    peers = (
        db.query(Agent)
        .filter(Agent.enabled.is_(True), Agent.status != "archivado", Agent.id != agent.id)
        .order_by(Agent.name)
        .limit(40)
        .all()
    )
    lines = [
        "## Mensajería entre agentes (supervisada)",
        f"Puedes coordinarte con otros agentes dejando mensajes con `{T_ENVIAR}` (asíncrono) y leer el "
        f"tablón con `{T_LEER}`. Contesta a un mensaje con en_respuesta_a. No entres en conversaciones "
        "circulares: escribe solo cuando aporte algo, y nunca para confirmar que has recibido un mensaje. "
        f"Para hablar con una persona usa `{T_NOTIFICAR}`.",
    ]
    if chans:
        lines.append("Escuchas los canales: " + ", ".join(f"#{c.slug}" for c in chans) + ".")
    if all_chans:
        lines.append("Canales disponibles: " + ", ".join(f"#{c.slug} ({c.name})" for c in all_chans) + ".")
    if peers:
        lines.append("Agentes: " + "; ".join(f"{a.slug} · {a.name}" for a in peers))
    try:
        from app.core.tenancy import current_department_id
        from app.services.department_service import list_departments

        cur = current_department_id()
        others = [d for d in list_departments(db, include_inactive=False) if str(d.id) != str(cur)]
        if cur and others:
            lines.append(
                "Otros departamentos de la empresa (escribe a slug@departamento; una persona aprueba cada "
                "mensaje entre departamentos y no compartís conocimiento propio): "
                + ", ".join(f"{d.slug} ({d.name})" for d in others[:20]) + "."
            )
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(lines)


def _notice_recipients(db: Session, agent: Agent, user: Any, session_id: Optional[str], run: Any) -> list[str]:
    from app.services import agent_bus as BUS
    from app.services import notices as N

    ids: list[str] = []
    in_delivery = BUS.current_delivery.get() is not None
    if run is not None and getattr(run, "created_by", None):
        ids.append(str(run.created_by))
    elif user is not None and not in_delivery:
        # Chat con una persona: el aviso es para ella. En el bus o en expedientes, para el responsable.
        from app.services.case_tools import current_step

        if current_step(db, session_id) is None:
            ids.append(str(user.id))
    ids += [u for u in N.agent_owner_ids(db, agent) if u not in ids]
    if not ids and user is not None:
        ids.append(str(user.id))
    return ids


def execute_bus_tool(db: Session, name: str, args: dict[str, Any], *, agent: Agent, user: Any = None,
                     session_id: Optional[str] = None, run: Any = None) -> str:
    from app.services import agent_bus as BUS
    from app.services import notices as N

    current = BUS.current_delivery.get()
    # Punto de guardado: un error del bus solo deshace lo de esta tool. Un db.rollback() completo
    # se llevaría lo pendiente del llamador (en el chat, el mensaje del usuario aún sin confirmar →
    # «Instance <ConversationMessage> is not persistent within this Session»).
    punto = db.begin_nested()

    def _deshacer() -> None:
        if punto.is_active:
            punto.rollback()

    try:
        if name == T_ENVIAR:
            if not bus_enabled(agent):
                return _json({"ok": False, "error": "La mensajería está desactivada para este agente"})
            reply_to = None
            ref = str(args.get("en_respuesta_a") or "").strip()
            if ref:
                reply_to = BUS.find_message(db, ref)
                if reply_to is None:
                    return _json({"ok": False, "error": f"No encuentro el mensaje {ref}"})
            thread = None
            if reply_to is None and current is not None:
                thread = current.get("hilo")
            elif reply_to is None and run is not None:
                thread = f"HIL-{str(run.correlation_id)[:20]}"
            msg = BUS.publish(
                db,
                sender_kind="agente",
                sender_ref=agent.slug,
                sender_label=agent.name,
                recipient=(str(args.get("destino") or "").strip() or None),
                channel=(str(args.get("canal") or "").strip().lstrip("#") or None),
                kind=str(args.get("tipo") or ("respuesta" if reply_to is not None else "instruccion")),
                subject=(str(args.get("asunto") or "").strip() or None),
                body=str(args.get("mensaje") or ""),
                data=args.get("datos") if isinstance(args.get("datos"), dict) else None,
                reply_to=reply_to,
                thread_id=thread,
                priority=str(args.get("prioridad") or "normal"),
                sender_session_id=session_id,
            )
            BUS.kick(db, msg)
            estado = {
                "en_cola": "en cola de entrega",
                "pendiente_aprobacion": "pendiente de que una persona lo apruebe",
                "retenido": f"retenido: {msg.held_reason}",
                "entregado": "sin destinatarios",
            }.get(msg.status, msg.status)
            return _json({"ok": True, "mensaje": msg.code, "hilo": msg.thread_id, "estado": estado,
                          "siguiente": "Sigue con tu trabajo; la respuesta, si la hay, llegará como mensaje nuevo."})
        if name == T_LEER:
            limite = max(1, min(30, int(args.get("limite") or 15)))
            canal = str(args.get("canal") or "").strip().lstrip("#") or None
            hilo = str(args.get("hilo") or "").strip() or None
            my_chans = {c.slug for c in BUS.channels_for_agent(db, agent)}
            if canal and canal not in my_chans:
                return _json({"ok": False, "error": f"No escuchas el canal #{canal}"})
            rows = BUS.list_messages(db, thread=hilo, channel=canal, limit=200)
            out = []
            for m in rows:
                mine = (m.recipient == agent.slug or m.sender_ref == agent.slug
                        or (m.channel in my_chans and m.recipient in (None, agent.slug)))
                if not mine or m.status in ("cancelado", "pendiente_aprobacion", "retenido"):
                    continue
                out.append({"codigo": m.code, "de": m.sender_label, "para": m.recipient or f"#{m.channel}",
                            "tipo": m.kind, "asunto": m.subject, "mensaje": m.body[:1500], "hilo": m.thread_id,
                            "estado": m.status, "fecha": BUS._iso(m.created_at)})
                if len(out) >= limite:
                    break
            return _json({"ok": True, "mensajes": out})
        if name == T_NOTIFICAR:
            tipo = str(args.get("tipo") or "aviso")
            titulo = str(args.get("titulo") or "").strip()
            cuerpo = str(args.get("mensaje") or "").strip()
            if not titulo:
                return _json({"ok": False, "error": "Falta el título"})
            link: dict[str, Any] | None = None
            if current is not None:
                link = {"tipo": "mensaje", "id": current["mensaje"], "hilo": current["hilo"]}
            elif run is not None:
                link = {"tipo": "ciclo", "id": str(run.id)}
            elif session_id:
                from app.services.case_tools import current_step

                step = current_step(db, session_id)
                link = ({"tipo": "expediente", "id": str(step.case_id)} if step is not None
                        else {"tipo": "consulta", "id": session_id})
            requires = bool(args.get("requiere_respuesta")) or tipo == "duda"
            if requires and link is not None and "hilo" not in link:
                link["hilo"] = f"HIL-{(session_id or str(getattr(run, 'id', '')))[:20]}"
            notices = N.notify(
                db, kind=tipo, title=titulo, body=cuerpo, agent=agent,
                user_ids=_notice_recipients(db, agent, user, session_id, run), link=link,
                requires_reply=requires, source="agente",
                correlation_id=(current or {}).get("hilo") or getattr(run, "correlation_id", None),
            )
            db.commit()
            return _json({"ok": True, "avisados": len(notices),
                          "siguiente": ("La respuesta te llegará como mensaje nuevo; mientras, sigue con lo que puedas."
                                        if requires else "Aviso entregado.")})
    except BUS.BusError as exc:
        _deshacer()
        return _json({"ok": False, "error": str(exc)})
    except N.NoticeError as exc:
        _deshacer()
        return _json({"ok": False, "error": str(exc)})
    except Exception:
        _deshacer()
        raise
    finally:
        if punto.is_active:  # salidas sin commit propio: se libera el punto de guardado
            punto.commit()
    return _json({"ok": False, "error": f"Herramienta desconocida: {name}"})
