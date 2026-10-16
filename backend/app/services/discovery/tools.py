"""Herramientas internas de los digital workers de Transformación (DW-T1…T4).

Se ofrecen solo a agentes con ``trigger_config.spider.rol``. La campaña se deduce del expediente en
curso (``origin_ref = spider:campaign:<id>``) o se indica con ``campana``; si no, la última activa.
Ninguna herramienta activa agentes ni lee contenido: todo son metadatos y seudónimos.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.discovery import (
    CAMPAIGN_ACTIVE,
    DiscoveryActivity,
    DiscoveryCampaign,
    DiscoveryCase,
    DiscoveryFinding,
    DiscoveryOpportunity,
    DiscoveryVariant,
    TransformationProposal,
)
from app.services.discovery.common import human_duration

logger = get_logger(__name__)

_CAMPANA = {"campana": {"type": "string", "description": "Id de la campaña (opcional: por defecto la del expediente)."}}


def _fn(name: str, desc: str, props: Optional[dict[str, Any]] = None, required: Optional[list[str]] = None) -> dict:
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": {**_CAMPANA, **(props or {})}, "required": required or []}}}


SCHEMAS: dict[str, dict[str, Any]] = {
    "discovery_estado_campana": _fn("discovery_estado_campana",
                                    "Estado de la campaña: fuentes, errores, volúmenes, clases y puerta de calidad."),
    "discovery_calidad": _fn("discovery_calidad", "Precisión del clasificador frente a las etiquetas humanas."),
    "discovery_pedir_etiquetas": _fn(
        "discovery_pedir_etiquetas", "Encarga a un puesto humano etiquetar artefactos dudosos (cola de etiquetado).",
        {"puesto": {"type": "string", "description": "Código del puesto (p. ej. ADM-01)."},
         "cantidad": {"type": "integer", "description": "Cuántos artefactos (por defecto 30)."}}, ["puesto"]),
    "discovery_procesos": _fn("discovery_procesos", "Procesos y grupos de casos reconstruidos con sus métricas clave."),
    "discovery_resumen_proceso": _fn(
        "discovery_resumen_proceso", "Análisis completo de un proceso: pasos, esperas, variantes y conformidad.",
        {"proceso": {"type": "string", "description": "Código del proceso (FAC-PROV) o «grupo:<nombre>»."}}, ["proceso"]),
    "discovery_consultar_casos": _fn(
        "discovery_consultar_casos", "Casos de un proceso con su secuencia de actividades (seudonimizados).",
        {"proceso": {"type": "string"}, "limite": {"type": "integer"}}, ["proceso"]),
    "discovery_actividades": _fn(
        "discovery_actividades", "Actividades de un proceso con su sistema y paso oficial asociado (o sin paso).",
        {"proceso": {"type": "string"}}, ["proceso"]),
    "discovery_nombrar_actividad": _fn(
        "discovery_nombrar_actividad", "Pone nombre de negocio a una actividad y/o la asocia a un paso oficial.",
        {"actividad": {"type": "string", "description": "Id de la actividad."},
         "nombre": {"type": "string"}, "paso": {"type": "string", "description": "Clave del paso oficial o vacío."}},
        ["actividad"]),
    "discovery_registrar_hallazgo": _fn(
        "discovery_registrar_hallazgo", "Registra un hallazgo con métricas y casos de evidencia.",
        {"proceso": {"type": "string"}, "tipo": {"type": "string", "enum": ["cuello", "sombra", "registro_tardio",
                                                                           "desvio", "retrabajo", "handoff",
                                                                           "herramienta_sombra", "no_documentado"]},
         "titulo": {"type": "string"}, "descripcion": {"type": "string"},
         "severidad": {"type": "string", "enum": ["baja", "media", "alta"]},
         "casos": {"type": "array", "items": {"type": "string"}}, "paso": {"type": "string"}},
        ["tipo", "titulo", "descripcion"]),
    "discovery_documentar_proceso": _fn(
        "discovery_documentar_proceso", "Escribe (o actualiza) el documento del proceso real en «procesos/».",
        {"proceso": {"type": "string"}}, ["proceso"]),
    "discovery_proponer_proceso": _fn(
        "discovery_proponer_proceso", "Crea en el mapa un proceso «descubierto» a partir de un grupo no documentado.",
        {"grupo": {"type": "string"}}, ["grupo"]),
    "discovery_hallazgos": _fn("discovery_hallazgos", "Hallazgos abiertos de la campaña.",
                               {"proceso": {"type": "string"}}),
    "discovery_oportunidades": _fn("discovery_oportunidades", "Oportunidades ordenadas por puntuación.",
                                   {"estado": {"type": "string"}}),
    "catalogo_buscar": _fn(
        "catalogo_buscar", "Busca agentes, skills, tools MCP y áreas de conocimiento parecidas (evita duplicar).",
        {"consulta": {"type": "string"}, "tipo": {"type": "string", "enum": ["todo", "agente", "skill", "mcp",
                                                                              "conocimiento"]}}, ["consulta"]),
    "transformacion_borrador": _fn(
        "transformacion_borrador", "Borrador del contrato de propuesta para una oportunidad (para revisarlo).",
        {"oportunidad": {"type": "string"}}, ["oportunidad"]),
    "transformacion_proponer": _fn(
        "transformacion_proponer", "Crea la propuesta (queda pendiente de una persona). Payload = contrato completo.",
        {"oportunidad": {"type": "string"}, "payload": {"type": "object"}, "titulo": {"type": "string"}},
        ["oportunidad", "payload"]),
    "transformacion_propuestas": _fn("transformacion_propuestas", "Propuestas y su estado.",
                                     {"estado": {"type": "string"}}),
    "evaluacion_replay": _fn("evaluacion_replay", "Replay del agente borrador sobre casos históricos.",
                             {"propuesta": {"type": "string", "description": "Código PT-xxxx"},
                              "casos": {"type": "integer"}}, ["propuesta"]),
    "evaluacion_sombra": _fn("evaluacion_sombra", "Aceptación en sombra del agente de la propuesta.",
                             {"propuesta": {"type": "string"}}, ["propuesta"]),
    "evaluacion_impacto": _fn("evaluacion_impacto", "Indicadores antes y después del despliegue.",
                              {"propuesta": {"type": "string"}}, ["propuesta"]),
    "evaluacion_veredicto": _fn(
        "evaluacion_veredicto", "Deja el veredicto razonado del Evaluador (no avanza la puerta).",
        {"propuesta": {"type": "string"}, "veredicto": {"type": "string", "enum": ["apto", "no_apto", "insuficiente"]},
         "nota": {"type": "string"}}, ["propuesta", "veredicto", "nota"]),
}

COMMON = ["discovery_estado_campana", "discovery_procesos"]
ROLE_TOOLS: dict[str, list[str]] = {
    "cartografo": COMMON + ["discovery_calidad", "discovery_pedir_etiquetas"],
    "analista": COMMON + ["discovery_resumen_proceso", "discovery_consultar_casos", "discovery_actividades",
                          "discovery_nombrar_actividad", "discovery_registrar_hallazgo",
                          "discovery_documentar_proceso", "discovery_proponer_proceso", "discovery_hallazgos"],
    "arquitecto": COMMON + ["discovery_resumen_proceso", "discovery_hallazgos", "discovery_oportunidades",
                            "catalogo_buscar", "transformacion_borrador", "transformacion_proponer",
                            "transformacion_propuestas"],
    "evaluador": COMMON + ["transformacion_propuestas", "evaluacion_replay", "evaluacion_sombra",
                           "evaluacion_impacto", "evaluacion_veredicto"],
}
SPIDER_TOOL_NAMES = frozenset(SCHEMAS)


def role_of(agent: Agent) -> Optional[str]:
    from app.services.discovery.unit import spider_role

    return spider_role(agent)


def tool_schemas(agent: Agent) -> list[dict[str, Any]]:
    return [SCHEMAS[n] for n in ROLE_TOOLS.get(role_of(agent) or "", [])]


def prompt_section(agent: Agent) -> str:
    role = role_of(agent)
    if not role:
        return ""
    return ("## Kiril Spider\n"
            "Trabajas sobre campañas de descubrimiento de procesos reales. Solo ves metadatos y seudónimos "
            "(A-0042); nunca intentes identificar a personas. Cita siempre las métricas y los casos de evidencia. "
            f"Tus herramientas de Spider: {', '.join(ROLE_TOOLS.get(role, []))}.")


def _json(d: Any) -> str:
    return json.dumps(d, ensure_ascii=False, default=str)


def _campaign(db: Session, args: dict[str, Any], session_id: Optional[str]) -> DiscoveryCampaign:
    cid = str(args.get("campana") or "").strip()
    if not cid and session_id:
        from app.models.case import Case
        from app.services.case_tools import current_step

        step = current_step(db, session_id)
        case = db.get(Case, step.case_id) if step else None
        if case is not None and (case.origin_ref or "").startswith("spider:campaign:"):
            cid = case.origin_ref.split(":", 2)[2]
    camp = db.get(DiscoveryCampaign, cid) if cid else None
    if camp is None:
        camp = (db.query(DiscoveryCampaign).filter(DiscoveryCampaign.status.in_(CAMPAIGN_ACTIVE))
                .order_by(DiscoveryCampaign.updated_at.desc()).first())
    if camp is None:
        camp = db.query(DiscoveryCampaign).order_by(DiscoveryCampaign.updated_at.desc()).first()
    if camp is None:
        raise ValueError("No hay campañas de descubrimiento")
    return camp


def _group_key(db: Session, camp: DiscoveryCampaign, ref: str) -> str:
    from app.models.org import OrgProcess

    ref = (ref or "").strip()
    analysis = (camp.stats or {}).get("analisis") or {}
    if ref in analysis:
        return ref
    if ref.startswith("grupo:") or f"grupo:{ref}" in analysis:
        return ref if ref.startswith("grupo:") else f"grupo:{ref}"
    proc = db.query(OrgProcess).filter(OrgProcess.code == ref).first()
    if proc is not None and proc.id in analysis:
        return proc.id
    raise ValueError(f"No hay análisis para «{ref}» en la campaña")


def _proposal(db: Session, code: str) -> TransformationProposal:
    p = (db.query(TransformationProposal)
         .filter((TransformationProposal.code == code) | (TransformationProposal.id == code)).first()) \
        if code else None
    if p is None:
        raise ValueError(f"No existe la propuesta {code}")
    return p


def execute(db: Session, name: str, args: dict[str, Any], *, agent: Agent, user: Any,
            session_id: Optional[str]) -> str:
    role = role_of(agent)
    if name not in ROLE_TOOLS.get(role or "", []):
        return _json({"ok": False, "error": f"La herramienta {name} no está disponible para este agente"})
    try:
        res = _run(db, name, args, agent=agent, user=user, session_id=session_id)
        db.commit()
        return _json({"ok": True, **res} if isinstance(res, dict) else {"ok": True, "resultado": res})
    except Exception as exc:  # noqa: BLE001 — el agente recibe el error y sigue
        db.rollback()
        logger.info("Spider: herramienta con error", extra_data={"tool": name, "error": str(exc)})
        return _json({"ok": False, "error": str(exc)})


def _run(db: Session, name: str, args: dict[str, Any], *, agent: Agent, user: Any, session_id: Optional[str]) -> Any:
    from app.services.discovery import classify, documents, evaluation, findings, opportunities, proposals
    from app.services.discovery.api_out import campaign_out

    camp = _campaign(db, args, session_id)
    analysis = (camp.stats or {}).get("analisis") or {}

    if name == "discovery_estado_campana":
        return campaign_out(db, camp, full=True)
    if name == "discovery_calidad":
        return classify.quality(db, camp)
    if name == "discovery_pedir_etiquetas":
        from app.services import case_service as CS

        n = int(args.get("cantidad") or 30)
        case = CS.create_case(db, title=f"Etiquetar {n} artefactos · {camp.name}", destination=str(args["puesto"]),
                              request=(f"Abre Descubrimiento → Etiquetado de la campaña «{camp.name}» y etiqueta {n} "
                                       "artefactos de la cola (entregable, coordinación, producción, estado o ruido)."),
                              expected="Etiquetas registradas", owner_user=user, created_by_agent=agent,
                              origin_kind="agente", origin_ref=f"spider:campaign:{camp.id}")
        return {"expediente": case.code}
    if name == "discovery_procesos":
        return {"procesos": [{"clave": k, "codigo": a.get("codigo"), "nombre": a.get("proceso") or a.get("grupo"),
                              "casos": a.get("casos"), "casos_mes": a.get("casos_mes"),
                              "lead_time": human_duration(a.get("lead_time_p50_s")),
                              "fitness": a.get("fitness_media"), "variantes": a.get("variantes")}
                             for k, a in analysis.items()]}
    if name == "discovery_resumen_proceso":
        a = dict(analysis[_group_key(db, camp, args["proceso"])])
        a["transiciones"] = a.get("transiciones", [])[:20]
        return a
    if name == "discovery_consultar_casos":
        gk = _group_key(db, camp, args["proceso"])
        q = db.query(DiscoveryCase).filter(DiscoveryCase.campaign_id == camp.id)
        q = q.filter(DiscoveryCase.cluster == gk[6:]) if gk.startswith("grupo:") else q.filter(DiscoveryCase.process_id == gk)
        rows = q.order_by(DiscoveryCase.start_ts.desc()).limit(min(50, int(args.get("limite") or 15))).all()
        return {"casos": [{"id": c.id, "clave": c.key, "inicio": c.start_ts, "duracion": human_duration(c.lead_time_s),
                           "actividades": c.activities, "conformidad": {k: (c.conformance or {}).get(k) for k in
                                                                       ("fitness", "omitidos", "fuera_de_sistema")}}
                          for c in rows]}
    if name == "discovery_actividades":
        gk = _group_key(db, camp, args["proceso"])
        q = db.query(DiscoveryActivity).filter(DiscoveryActivity.campaign_id == camp.id)
        q = q.filter(DiscoveryActivity.process_id.is_(None)) if gk.startswith("grupo:") else \
            q.filter(DiscoveryActivity.process_id == gk)
        return {"actividades": [{"id": a.id, "nombre": a.name, "sistema": a.system, "paso": a.step_key,
                                 "en_sistema_oficial": a.in_official_system, "eventos": a.n_events,
                                 "nombrada_por": a.named_by} for a in q.order_by(DiscoveryActivity.n_events.desc())]}
    if name == "discovery_nombrar_actividad":
        a = db.get(DiscoveryActivity, str(args["actividad"]))
        if a is None or a.campaign_id != camp.id:
            raise ValueError("Actividad no encontrada en la campaña")
        if args.get("nombre"):
            a.name = str(args["nombre"])[:200]
        if "paso" in args:
            a.step_key = str(args.get("paso") or "") or None
        a.named_by = "agente"
        return {"actividad": a.id, "nombre": a.name, "paso": a.step_key,
                "nota": "Se aplica en el próximo análisis de la campaña"}
    if name == "discovery_registrar_hallazgo":
        from app.models.org import OrgProcess

        proc = db.query(OrgProcess).filter(OrgProcess.code == args.get("proceso")).first() if args.get("proceso") else None
        f = DiscoveryFinding(campaign_id=camp.id, kind=args["tipo"], process_id=proc.id if proc else None,
                             step_key=args.get("paso"), title=str(args["titulo"])[:300],
                             description=args.get("descripcion"), severity=args.get("severidad") or "media",
                             evidence_case_ids=list(args.get("casos") or [])[:20], metrics={},
                             created_by="agente", fingerprint=f"{camp.id}|agente|{args['titulo']}"[:200])
        db.add(f)
        db.flush()
        return {"hallazgo": f.id}
    if name == "discovery_documentar_proceso":
        return {"documento": documents.write_process_doc(db, camp, _group_key(db, camp, args["proceso"]))}
    if name == "discovery_proponer_proceso":
        proc = documents.propose_process(db, camp, str(args["grupo"]).replace("grupo:", ""))
        return {"proceso": proc.code, "estado": proc.status, "nota": "Queda como «descubierto»: lo revisa una persona"}
    if name == "discovery_hallazgos":
        q = db.query(DiscoveryFinding).filter(DiscoveryFinding.campaign_id == camp.id,
                                              DiscoveryFinding.status == "abierto")
        if args.get("proceso"):
            from app.models.org import OrgProcess

            proc = db.query(OrgProcess).filter(OrgProcess.code == args["proceso"]).first()
            q = q.filter(DiscoveryFinding.process_id == (proc.id if proc else None))
        return {"hallazgos": [findings.finding_out(f) | {"evidencias": (f.evidence_case_ids or [])[:5]} for f in q]}
    if name == "discovery_oportunidades":
        q = db.query(DiscoveryOpportunity).filter(DiscoveryOpportunity.campaign_id == camp.id)
        if args.get("estado"):
            q = q.filter(DiscoveryOpportunity.status == args["estado"])
        return {"oportunidades": [opportunities.opportunity_out(o) for o in q.order_by(DiscoveryOpportunity.score.desc())]}
    if name == "catalogo_buscar":
        return {"resultados": proposals.catalog_search(db, str(args["consulta"]), str(args.get("tipo") or "todo"))}
    if name == "transformacion_borrador":
        opp = db.get(DiscoveryOpportunity, str(args["oportunidad"]))
        if opp is None:
            raise ValueError("Oportunidad no encontrada")
        return {"payload": proposals.draft_from_opportunity(db, opp)}
    if name == "transformacion_proponer":
        opp = db.get(DiscoveryOpportunity, str(args["oportunidad"]))
        if opp is None:
            raise ValueError("Oportunidad no encontrada")
        payload = args["payload"] if isinstance(args["payload"], dict) else json.loads(str(args["payload"]))
        case_id = None
        if session_id:
            from app.services.case_tools import current_step

            step = current_step(db, session_id)
            case_id = step.case_id if step else None
        prop = proposals.create_proposal(db, payload, opportunity=opp, campaign=camp, title=args.get("titulo"),
                                         created_by="agente", agent=agent, case_id=case_id)
        return {"propuesta": prop.code, "estado": prop.status, "bloqueo": prop.blocked_reason,
                "siguiente": "Una persona con permiso de Transformación debe aprobarla"}
    if name == "transformacion_propuestas":
        q = db.query(TransformationProposal)
        if args.get("estado"):
            q = q.filter(TransformationProposal.status == args["estado"])
        return {"propuestas": [proposals.proposal_out(db, p) for p in q.order_by(TransformationProposal.created_at.desc())]}
    if name == "evaluacion_replay":
        ev = evaluation.replay(db, _proposal(db, str(args["propuesta"])), args.get("casos"), created_by="agente")
        return {"evaluacion": ev.id, "veredicto": ev.verdict, "nota": ev.note, "casos": ev.cases,
                "resultados": (ev.metrics or {}).get("resultados", [])[:10]}
    if name == "evaluacion_sombra":
        ev = evaluation.shadow(db, _proposal(db, str(args["propuesta"])))
        return {"revisados": ev.cases, "aceptacion": ev.acceptance, "detalle": ev.metrics}
    if name == "evaluacion_impacto":
        return evaluation.impact(db, _proposal(db, str(args["propuesta"])))
    if name == "evaluacion_veredicto":
        from app.models.discovery import TransformationEvaluation

        prop = _proposal(db, str(args["propuesta"]))
        ev = TransformationEvaluation(proposal_id=prop.id, kind="veredicto", verdict=args["veredicto"],
                                      note=str(args["nota"])[:4000], created_by="agente")
        db.add(ev)
        db.flush()
        return {"evaluacion": ev.id}
    raise ValueError(f"Herramienta desconocida: {name}")
