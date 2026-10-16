"""Propuestas de intervención: contrato, validación, puertas humanas y efectos en CWP.

Flujos (cada flecha es una decisión de una persona con permiso de edición):

- ``delegar``:   propuesta → aprobada → replay → sombra → hitl → hotl → medida
- resto:         propuesta → aprobada → implantada → medida

Nada se activa solo: al aprobar, el agente nace como ``prototipo`` y desactivado; en «sombra» se
activa con revisión humana de cada resultado (expedientes); para subir a HITL/HOTL hace falta una
aceptación sostenida medida en los propios expedientes.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.discovery import (
    INTERVENTIONS,
    OPP_DEPLOYED,
    OPP_DISCARDED,
    OPP_MEASURED,
    OPP_PROPOSED,
    P_APPROVED,
    P_DISCARDED,
    P_HITL,
    P_HOTL,
    P_MEASURED,
    P_PROPOSED,
    P_REPLAY,
    P_SHADOW,
    DiscoveryCampaign,
    DiscoveryOpportunity,
    TransformationEvaluation,
    TransformationProposal,
)
from app.services.discovery.common import similarity

logger = get_logger(__name__)

P_IMPLEMENTED = "implantada"
FLOW_DELEGATE = [P_PROPOSED, P_APPROVED, P_REPLAY, P_SHADOW, P_HITL, P_HOTL, P_MEASURED]
FLOW_OTHER = [P_PROPOSED, P_APPROVED, P_IMPLEMENTED, P_MEASURED]
LEVEL_BY_STATUS = {P_SHADOW: 2, P_HITL: 3, P_HOTL: 4}


class ProposalError(ValueError):
    pass


# ─────────────────────────── contrato ───────────────────────────


class SkillSpec(BaseModel):
    slug: str
    name: str
    summary: Optional[str] = None
    flujo: list[str] = Field(default_factory=list)
    done_when: dict[str, Any] = Field(default_factory=dict)
    required_tools: list[str] = Field(default_factory=list)
    guardrails: list[str] = Field(default_factory=list)


class AgentSpec(BaseModel):
    name: str
    mission: str
    reglas: list[str] = Field(default_factory=list)
    responsable_puesto: Optional[str] = None
    skills_existentes: list[str] = Field(default_factory=list)
    skills_nuevas: list[SkillSpec] = Field(default_factory=list)
    mcp_tools: list[str] = Field(default_factory=list)
    knowledge_areas: dict[str, Literal["read", "write"]] = Field(default_factory=dict)
    trigger_config: dict[str, Any] = Field(default_factory=dict)
    checkpoints: list[str] = Field(default_factory=list)

    @field_validator("name", "mission")
    @classmethod
    def _not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("obligatorio")
        return v.strip()


class Ampliacion(BaseModel):
    agente: str  # slug del agente existente
    skills_añadir: list[str] = Field(default_factory=list)
    mcp_tools_añadir: list[str] = Field(default_factory=list)
    reglas_añadir: list[str] = Field(default_factory=list)
    mision: Optional[str] = None


class Catalogo(BaseModel):
    consultado: bool = False
    candidatos: list[dict[str, Any]] = Field(default_factory=list)
    motivo_no_ampliar: Optional[str] = None


class ProposalPayload(BaseModel):
    intervencion: Literal["abandonar", "redisenar", "automatizar", "delegar", "mantener"]
    modo: Optional[Literal["nuevo", "ampliar"]] = None
    proceso: Optional[str] = None
    pasos: list[str] = Field(default_factory=list)
    justificacion: str
    evidencia_casos: list[str] = Field(default_factory=list)
    autonomia: dict[str, int] = Field(default_factory=lambda: {"hoy": 0, "objetivo": 3})
    kpis_base: dict[str, Any] = Field(default_factory=dict)
    kpis_objetivo: dict[str, Any] = Field(default_factory=dict)
    riesgos: list[str] = Field(default_factory=list)
    cambios_proceso: list[dict[str, str]] = Field(default_factory=list)
    agente: Optional[AgentSpec] = None
    ampliacion: Optional[Ampliacion] = None
    catalogo: Catalogo = Field(default_factory=Catalogo)
    casos_prueba: int = 20

    @field_validator("autonomia")
    @classmethod
    def _levels(cls, v: dict[str, int]) -> dict[str, int]:
        for k in ("hoy", "objetivo"):
            if not 0 <= int(v.get(k, 0)) <= 5:
                raise ValueError("los niveles de autonomía van de 0 a 5")
        return {"hoy": int(v.get("hoy", 0)), "objetivo": int(v.get("objetivo", 0))}


def parse_payload(data: dict[str, Any]) -> ProposalPayload:
    try:
        p = ProposalPayload.model_validate(data)
    except ValidationError as exc:
        msgs = "; ".join(f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors()[:6])
        raise ProposalError(f"Propuesta no válida: {msgs}") from exc
    if p.intervencion == "delegar":
        if p.modo not in ("nuevo", "ampliar"):
            raise ProposalError("Con «delegar» hay que indicar modo: nuevo o ampliar")
        if p.modo == "nuevo" and p.agente is None:
            raise ProposalError("Con «delegar · nuevo» hay que describir el agente")
        if p.modo == "ampliar" and p.ampliacion is None:
            raise ProposalError("Con «delegar · ampliar» hay que indicar el agente y los cambios")
        if p.modo == "nuevo" and (not p.catalogo.consultado or not (p.catalogo.motivo_no_ampliar or "").strip()):
            raise ProposalError("Antes de proponer un agente nuevo hay que buscar en el catálogo y explicar "
                                "por qué no basta con ampliar uno existente (catalogo.motivo_no_ampliar)")
    elif p.agente is not None or p.ampliacion is not None:
        raise ProposalError(f"La intervención «{p.intervencion}» no crea ni amplía agentes")
    return p


# ─────────────────────────── catálogo ───────────────────────────


def catalog_search(db: Session, query: str, tipo: str = "todo", limit: int = 8) -> list[dict[str, Any]]:
    """Busca agentes, skills, tools MCP y áreas de conocimiento parecidas (para no duplicar)."""
    from app.models.knowledge_area import KnowledgeArea
    from app.models.mcp_tool import McpTool
    from app.models.skill import Skill

    out: list[dict[str, Any]] = []
    if tipo in ("todo", "agente"):
        for a in db.query(Agent).filter(Agent.status != "archivado").all():
            s = max(similarity(query, a.name), similarity(query, a.mission or ""))
            if s > 0:
                out.append({"tipo": "agente", "slug": a.slug, "nombre": a.name, "similitud": round(s, 2),
                            "estado": a.status, "activo": a.enabled})
    if tipo in ("todo", "skill"):
        for sk in db.query(Skill).filter(Skill.status != "archivado").all():
            s = max(similarity(query, sk.name), similarity(query, sk.summary or ""))
            if s > 0:
                out.append({"tipo": "skill", "slug": sk.slug, "nombre": sk.name, "similitud": round(s, 2)})
    if tipo in ("todo", "mcp"):
        for t in db.query(McpTool).all():
            s = max(similarity(query, t.name.replace("_", " ")), similarity(query, t.description or ""))
            if s > 0:
                out.append({"tipo": "mcp", "slug": t.slug, "nombre": t.name, "gobierno": t.governance or "sin clasificar",
                            "similitud": round(s, 2)})
    if tipo in ("todo", "conocimiento"):
        for ar in db.query(KnowledgeArea).all():
            s = max(similarity(query, ar.name), similarity(query, ar.description or ""))
            if s > 0:
                out.append({"tipo": "conocimiento", "slug": ar.slug, "nombre": ar.name, "ruta": ar.path_prefix,
                            "similitud": round(s, 2)})
    return sorted(out, key=lambda x: -x["similitud"])[:limit]


def blockers(db: Session, p: ProposalPayload) -> list[str]:
    """Lo que impide aprobar: tools que no existen o sin clasificar, agentes que no existen."""
    from app.models.mcp_tool import McpTool
    from app.models.skill import Skill

    out: list[str] = []
    tools = list(p.agente.mcp_tools if p.agente else []) + list(p.ampliacion.mcp_tools_añadir if p.ampliacion else [])
    for slug in tools:
        t = db.query(McpTool).filter((McpTool.slug == slug) | (McpTool.name == slug)).first()
        if t is None:
            out.append(f"La tool «{slug}» no existe: hay que registrar su conector (Herramientas → Conectores MCP)")
        elif not (t.governance or "").strip():
            out.append(f"La tool «{slug}» está sin clasificar: clasifícala (lectura, escritura o efecto externo)")
    skills = list(p.agente.skills_existentes if p.agente else []) + list(p.ampliacion.skills_añadir if p.ampliacion else [])
    nuevas = {s.slug for s in (p.agente.skills_nuevas if p.agente else [])}
    for slug in skills:
        if slug not in nuevas and db.query(Skill).filter(Skill.slug == slug).first() is None:
            out.append(f"La skill «{slug}» no existe")
    if p.ampliacion is not None and db.query(Agent).filter(Agent.slug == p.ampliacion.agente).first() is None:
        out.append(f"El agente «{p.ampliacion.agente}» no existe")
    return out


# ─────────────────────────── plantillas del motor ───────────────────────────


def _doc_word(db: Session, opp: DiscoveryOpportunity) -> str:
    from app.models.org import OrgProcess

    proc = db.get(OrgProcess, opp.process_id) if opp.process_id else None
    if proc and "factur" in proc.name.lower():
        return "factura"
    return "documento"


def draft_from_opportunity(db: Session, opp: DiscoveryOpportunity) -> dict[str, Any]:
    """Borrador determinista del contrato (el Arquitecto puede refinarlo antes de proponer)."""
    from app.models.org import OrgPosition, OrgProcess
    from app.services.discovery.opportunities import evidence_cases

    proc = db.get(OrgProcess, opp.process_id) if opp.process_id else None
    analysis = ((db.get(DiscoveryCampaign, opp.campaign_id).stats or {}).get("analisis") or {}).get(opp.process_id or "", {})
    cases = evidence_cases(db, opp, limit=50)
    step_metrics = {s["key"]: s for s in analysis.get("pasos") or []}
    steps = list(opp.steps or [])
    owner_pos = db.get(OrgPosition, proc.owner_position_id) if proc and proc.owner_position_id else None
    doc = _doc_word(db, opp)
    base: dict[str, Any] = {}
    target: dict[str, Any] = {}
    if analysis.get("registro_oficial_p50_s") is not None:
        base["registro_oficial_p50_h"] = round(analysis["registro_oficial_p50_s"] / 3600, 1)
    if analysis.get("lead_time_p50_s"):
        base["lead_time_p50_h"] = round(analysis["lead_time_p50_s"] / 3600, 1)
    for k in steps:
        if k in step_metrics:
            base[f"{k}.espera_p50_h"] = round(step_metrics[k]["espera_p50_s"] / 3600, 1)
            base[f"{k}.fuera_de_sistema_pct"] = step_metrics[k]["fuera_de_sistema_pct"]
    payload: dict[str, Any] = {
        "intervencion": opp.suggested_intervention,
        "proceso": proc.code if proc else None,
        "pasos": steps,
        "justificacion": opp.description or opp.title,
        "evidencia_casos": [c.id for c in cases[:20]],
        "riesgos": [],
        "casos_prueba": 20,
    }
    pattern = opp.pattern
    if pattern == "triage_entrada":
        target = {"registro_oficial_p50_h": 0.25}
        payload.update(modo="nuevo", autonomia={"hoy": 0, "objetivo": 3}, agente={
            "name": f"Triage de {doc}s",
            "mission": (f"Recibe las {doc}s que llegan por correo, extrae los datos clave (emisor, número, fecha, "
                        f"importe), detecta duplicados y abre el registro en Jira con el documento adjunto el mismo día."),
            "reglas": [
                "No aprueba, no contabiliza y no paga.",
                "Si falta un dato obligatorio, deja el registro en «pendiente de datos» y avisa a la persona responsable.",
                "Escala a una persona si el emisor es nuevo o el importe supera el umbral de la empresa.",
            ],
            "responsable_puesto": owner_pos.code if owner_pos else None,
            "skills_nuevas": [{
                "slug": f"alta-{doc}-jira", "name": f"Alta de {doc} en Jira",
                "summary": f"Registrar una {doc} recibida por correo como incidencia de Jira",
                "flujo": ["Buscar correos nuevos con adjunto en el buzón de entrada",
                          "Extraer número, emisor, fecha e importe del documento",
                          "Comprobar en Jira que no existe ya (duplicados)",
                          "Crear la incidencia con el documento adjunto y los datos extraídos"],
                "done_when": {"criterio": "Incidencia creada en Jira con el documento adjunto"},
                "required_tools": ["m365_correo_buscar", "m365_adjuntos", "jira_buscar", "jira_crear_issue"],
                "guardrails": ["Nunca borra correos", "Nunca cambia el estado más allá de «Registrada»"],
            }],
            "mcp_tools": ["m365_correo_buscar", "m365_correo_leer", "m365_adjuntos", "jira_buscar", "jira_crear_issue"],
            "knowledge_areas": {"procesos/": "read"},
            "trigger_config": {"programadas": [{"id": "TRG-TRIAGE-ENTRADA", "cron": "*/30 8-19 * * 1-5",
                                                "timezone": "Europe/Madrid",
                                                "tarea": f"Revisa las {doc}s nuevas del buzón y regístralas en Jira.",
                                                "activa": False}]},
            "checkpoints": ["emisor nuevo", "importe por encima del umbral"],
        }, riesgos=["Duplicados si el emisor reenvía el mismo documento", "Datos mal extraídos de PDF escaneados"])
    elif pattern == "validacion_asistida":
        target = {f"{k}.fuera_de_sistema_pct": 0.1 for k in steps}
        payload.update(modo="nuevo", autonomia={"hoy": 0, "objetivo": 3}, agente={
            "name": f"Validación de {doc}s",
            "mission": (f"Comprueba cada {doc} registrada contra la documentación de soporte disponible (albarán, "
                        "pedido) y deja el resultado en el registro. Si no cuadra, lo devuelve a la persona "
                        "responsable con la discrepancia concreta."),
            "reglas": ["No modifica importes ni datos del documento.",
                       "Si no encuentra el soporte, pregunta una sola vez al puesto que lo custodia y espera.",
                       "Deja siempre la evidencia de la comprobación en el registro."],
            "responsable_puesto": owner_pos.code if owner_pos else None,
            "skills_nuevas": [{
                "slug": f"validar-{doc}-soporte", "name": f"Validar {doc} contra soporte",
                "summary": "Cruce de documento contra albarán y pedido",
                "flujo": ["Leer la incidencia y el documento", "Buscar el soporte (albarán, pedido)",
                          "Comparar importes y líneas", "Comentar el resultado y pasar a «Validada» o devolver"],
                "done_when": {"criterio": "Resultado de la validación comentado en la incidencia"},
                "required_tools": ["jira_incidencia", "jira_comentar", "m365_correo_buscar", "m365_fichero_buscar"],
                "guardrails": ["No transiciona a «Aprobada»"],
            }],
            "mcp_tools": ["jira_incidencia", "jira_comentar", "jira_transicionar", "m365_correo_buscar",
                          "m365_fichero_buscar"],
            "knowledge_areas": {"procesos/": "read"},
            "checkpoints": ["discrepancia de importe"],
        }, riesgos=["Soporte en formatos no legibles", "Cambios de criterio de validación"])
    elif pattern == "cola":
        target = {"espera_p50_h": "−50 %"}
        payload.update(modo="nuevo", autonomia={"hoy": 0, "objetivo": 2}, agente={
            "name": "Preparador de cola",
            "mission": "Prepara el trabajo pendiente de la cola (datos, documentos, propuesta de decisión) para "
                       "que la persona solo tenga que decidir.",
            "reglas": ["No decide: propone y deja la decisión a la persona."],
            "responsable_puesto": owner_pos.code if owner_pos else None,
            "mcp_tools": ["jira_buscar", "jira_incidencia", "jira_comentar"],
            "knowledge_areas": {"procesos/": "read"},
        })
    elif pattern == "aprobacion_en_sistema":
        target = {f"{k}.fuera_de_sistema_pct": 0.05 for k in steps}
        payload.update(autonomia={"hoy": 0, "objetivo": 0}, cambios_proceso=[{
            "paso": steps[0] if steps else "", "cambio":
            "La aprobación se da en Jira (transición por el puesto aprobador, con la evidencia adjunta). El correo "
            "deja de ser vía de aprobación; los OK por correo se rechazan y se redirigen a Jira."}],
            riesgos=["Resistencia al cambio del aprobador", "Aprobaciones urgentes fuera de horario"])
    elif pattern == "registro_paralelo":
        payload.update(autonomia={"hoy": 0, "objetivo": 0}, cambios_proceso=[{
            "paso": "", "cambio": (f"Retirar «{opp.title.split('«')[-1].rstrip('»')}». Sustituirlo por un filtro "
                                   "guardado o un panel en el sistema oficial con los mismos datos.")}],
            riesgos=["Datos que solo están en la hoja: migrarlos antes de retirarla"])
    elif pattern == "documentar":
        payload.update(autonomia={"hoy": 0, "objetivo": 0}, cambios_proceso=[{
            "paso": "", "cambio": "Crear el proceso en el mapa a partir de la variante principal descubierta y "
                                  "asignarle dueño, carriles y pasos."}])
    else:
        payload.update(autonomia={"hoy": 0, "objetivo": 0}, cambios_proceso=[{"paso": ",".join(steps),
                                                                               "cambio": opp.description or ""}])
    payload["kpis_base"], payload["kpis_objetivo"] = base, target

    # Deduplicación obligatoria contra el catálogo
    if payload.get("agente"):
        query = f"{payload['agente']['name']} {payload['agente']['mission']}"
        cands = [c for c in catalog_search(db, query, "agente") if not c["slug"].startswith("dw-t")]
        payload["catalogo"] = {"consultado": True, "candidatos": cands[:5]}
        if cands and cands[0]["similitud"] >= 0.6:
            payload["modo"] = "ampliar"
            payload["ampliacion"] = {"agente": cands[0]["slug"],
                                     "mcp_tools_añadir": payload["agente"]["mcp_tools"],
                                     "reglas_añadir": payload["agente"]["reglas"],
                                     "skills_añadir": [s["slug"] for s in payload["agente"].get("skills_nuevas", [])]}
            payload["agente"] = None
        else:
            best = cands[0] if cands else None
            payload["catalogo"]["motivo_no_ampliar"] = (
                f"Ningún agente del catálogo cubre esta misión (mejor coincidencia: {best['nombre']}, "
                f"similitud {best['similitud']})" if best else "No hay agentes parecidos en el catálogo")
    return payload


# ─────────────────────────── alta y ciclo de vida ───────────────────────────


def _next_code(db: Session) -> str:
    n = db.query(func.count(TransformationProposal.id)).scalar() or 0
    return f"PT-{n + 1:04d}"


def create_proposal(db: Session, data: dict[str, Any], *, opportunity: Optional[DiscoveryOpportunity] = None,
                    campaign: Optional[DiscoveryCampaign] = None, title: Optional[str] = None,
                    created_by: str = "humano", agent: Optional[Agent] = None,
                    case_id: Optional[str] = None) -> TransformationProposal:
    from app.models.org import OrgProcess

    p = parse_payload(data)
    proc = db.query(OrgProcess).filter(OrgProcess.code == p.proceso).first() if p.proceso else None
    if p.proceso and proc is None:
        raise ProposalError(f"No existe el proceso {p.proceso}")
    if proc is not None:
        keys = {s.key for s in proc.steps}
        unknown = [k for k in p.pasos if k not in keys]
        if unknown:
            raise ProposalError(f"Pasos desconocidos en {proc.code}: {', '.join(unknown)}")
    if opportunity is not None:
        active = (db.query(TransformationProposal)
                  .filter(TransformationProposal.opportunity_id == opportunity.id,
                          TransformationProposal.status.notin_([P_DISCARDED, P_MEASURED])).first())
        if active is not None:
            raise ProposalError(f"La oportunidad ya tiene la propuesta {active.code} en curso")
    prop = TransformationProposal(
        code=_next_code(db),
        campaign_id=(campaign.id if campaign else opportunity.campaign_id if opportunity else None),
        opportunity_id=opportunity.id if opportunity else None,
        process_id=proc.id if proc else (opportunity.process_id if opportunity else None),
        title=(title or (opportunity.title if opportunity else f"Intervención {p.intervencion}"))[:300],
        intervention=p.intervencion, mode=p.modo, payload=p.model_dump(), status=P_PROPOSED,
        kpis_base=p.kpis_base, kpis_objetivo=p.kpis_objetivo, created_by=created_by,
        created_by_agent_id=agent.id if agent else None, case_id=case_id,
        history=[{"a": P_PROPOSED, "por": agent.name if agent else created_by,
                  "en": datetime.utcnow().isoformat(timespec="seconds")}],
    )
    target = None
    if p.ampliacion is not None:
        target = db.query(Agent).filter(Agent.slug == p.ampliacion.agente).first()
        prop.target_agent_id = target.id if target else None
    issues = blockers(db, p)
    prop.blocked_reason = "\n".join(issues) or None
    db.add(prop)
    if opportunity is not None:
        opportunity.status = OPP_PROPOSED
    db.flush()
    return prop


def revalidate(db: Session, prop: TransformationProposal) -> list[str]:
    p = parse_payload(prop.payload or {})
    issues = blockers(db, p)
    prop.blocked_reason = "\n".join(issues) or None
    return issues


def update_payload(db: Session, prop: TransformationProposal, data: dict[str, Any]) -> TransformationProposal:
    if prop.status != P_PROPOSED:
        raise ProposalError("Solo se puede editar una propuesta que aún no se ha aprobado")
    p = parse_payload(data)
    prop.payload = p.model_dump()
    prop.intervention, prop.mode = p.intervencion, p.modo
    prop.kpis_base, prop.kpis_objetivo = p.kpis_base, p.kpis_objetivo
    revalidate(db, prop)
    db.flush()
    return prop


def flow_for(prop: TransformationProposal) -> list[str]:
    return FLOW_DELEGATE if prop.intervention == "delegar" else FLOW_OTHER


def next_status(prop: TransformationProposal) -> Optional[str]:
    flow = flow_for(prop)
    if prop.status not in flow:
        return None
    i = flow.index(prop.status)
    return flow[i + 1] if i + 1 < len(flow) else None


def _log(prop: TransformationProposal, to: str, who: str, note: Optional[str]) -> None:
    hist = list(prop.history or [])
    hist.append({"de": prop.status, "a": to, "por": who, "en": datetime.utcnow().isoformat(timespec="seconds"),
                 "nota": note})
    prop.history = hist
    prop.status = to


def _user_label(user: Any) -> str:
    return getattr(user, "email", None) or "persona"


def _position_user_id(db: Session, code: Optional[str]) -> Optional[str]:
    if not code:
        return None
    from app.models.org import OrgPerson, OrgPosition

    pos = db.query(OrgPosition).filter(OrgPosition.code == code).first()
    if pos is None:
        return None
    person = db.query(OrgPerson).filter(OrgPerson.position_id == pos.id, OrgPerson.user_id.isnot(None)).first()
    return person.user_id if person else None


def _tool_grants(db: Session, slugs: list[str]) -> list[dict[str, Any]]:
    from app.models.mcp_server import McpServer
    from app.models.mcp_tool import McpTool

    by_server: dict[str, list[str]] = {}
    for slug in slugs:
        t = db.query(McpTool).filter((McpTool.slug == slug) | (McpTool.name == slug)).first()
        if t is not None:
            by_server.setdefault(t.server_id, []).append(t.id)
    out = []
    for sid, tool_ids in by_server.items():
        server = db.get(McpServer, sid)
        if server is not None:
            out.append({"mcp_slug": server.slug, "access_level": "custom", "tool_ids": tool_ids})
    return out


def _knowledge_grants(db: Session, areas: dict[str, str]) -> list[dict[str, str]]:
    from app.models.knowledge_area import KnowledgeArea

    out = []
    for prefix, level in areas.items():
        prefix_n = prefix if prefix.endswith("/") else prefix + "/"
        area = db.query(KnowledgeArea).filter((KnowledgeArea.path_prefix == prefix_n) | (KnowledgeArea.slug == prefix)).first()
        if area is not None:
            out.append({"area_slug": area.slug, "access_level": level})
    return out


def _create_draft_agent(db: Session, prop: TransformationProposal, p: ProposalPayload, user: Any) -> Agent:
    from app.models.skill import Skill
    from app.services import agent_catalog_service as catalog

    spec = p.agente
    assert spec is not None
    for s in spec.skills_nuevas:
        if db.query(Skill).filter(Skill.slug == s.slug).first() is None:
            db.add(Skill(slug=s.slug, name=s.name, version="v1", status="prototipo", summary=s.summary,
                         description=f"Propuesta {prop.code} (Kiril Spider)", flujo=s.flujo, reglas=[],
                         done_when=s.done_when or {}, required_tools=s.required_tools, guardrails=s.guardrails,
                         history=[]))
    db.flush()
    owner = _position_user_id(db, spec.responsable_puesto) or getattr(user, "id", None)
    trigger = {**(spec.trigger_config or {}),
               "orquestacion": {"activa": True, "revision": "siempre"},
               "spider": {"propuesta": prop.code, "checkpoints": spec.checkpoints}}
    data = {
        "name": spec.name, "mission": spec.mission, "reglas": spec.reglas, "enabled": False,
        "owner_user_id": owner, "trigger_config": trigger,
        "skill_slugs": list(dict.fromkeys(spec.skills_existentes + [s.slug for s in spec.skills_nuevas])),
        "knowledge_grants": _knowledge_grants(db, spec.knowledge_areas),
        "mcp_grants": _tool_grants(db, spec.mcp_tools),
    }
    agent = catalog.create_agent(db, data, creator=user)
    agent.enabled = False
    return agent


def _extend_agent(db: Session, prop: TransformationProposal, p: ProposalPayload, user: Any) -> Agent:
    """Ampliar = copia desactivada con los cambios; el agente en producción no se toca hasta la sombra."""
    from app.services import agent_catalog_service as catalog

    amp = p.ampliacion
    assert amp is not None
    original = db.query(Agent).filter(Agent.slug == amp.agente).first()
    if original is None:
        raise ProposalError(f"El agente «{amp.agente}» no existe")
    copy = catalog.duplicate_agent(db, original, creator=user)
    copy.name = f"{original.name} · {prop.code}"
    copy.reglas = list(dict.fromkeys(list(copy.reglas or []) + amp.reglas_añadir))
    if amp.mision:
        copy.mission = amp.mision
    if amp.skills_añadir:
        catalog.sync_skills(db, copy, [s.slug for s in copy.skills] + amp.skills_añadir)
    if amp.mcp_tools_añadir:
        current = []
        for g in copy.mcp_grants:
            current.append({"mcp_slug": g.mcp_server.slug, "access_level": g.access_level,
                            "tool_ids": [tg.mcp_tool_id for tg in copy.mcp_tool_grants
                                         if tg.mcp_tool and tg.mcp_tool.server_id == g.mcp_server_id]})
        for extra in _tool_grants(db, amp.mcp_tools_añadir):
            same = next((c for c in current if c["mcp_slug"] == extra["mcp_slug"]), None)
            if same is None:
                current.append(extra)
            elif same["access_level"] == "custom":
                same["tool_ids"] = list(dict.fromkeys(same["tool_ids"] + extra["tool_ids"]))
        catalog.sync_mcp_grants(db, copy, current)
    tc = dict(copy.trigger_config or {})
    tc["spider"] = {"propuesta": prop.code, "amplia": original.slug}
    copy.trigger_config = tc
    copy.enabled = False
    db.flush()
    return copy


def _apply_to_steps(db: Session, prop: TransformationProposal, p: ProposalPayload, *, agent_id: Optional[str] = None,
                    current_level: Optional[int] = None) -> None:
    from app.models.org import OrgProcess, OrgProcessStep

    if not prop.process_id:
        return
    steps = db.query(OrgProcessStep).filter(OrgProcessStep.process_id == prop.process_id,
                                            OrgProcessStep.key.in_(p.pasos or ["__ninguno__"])).all()
    for s in steps:
        s.dara = p.intervencion
        s.target_level = p.autonomia.get("objetivo", s.target_level)
        if agent_id is not None:
            s.agent_id = agent_id
        if current_level is not None:
            s.current_level = current_level
    if p.intervencion in ("redisenar", "abandonar"):
        proc = db.get(OrgProcess, prop.process_id)
        if proc is not None and proc.status == "activo":
            proc.status = "en_rediseno"


def approve(db: Session, prop: TransformationProposal, user: Any, note: Optional[str] = None) -> TransformationProposal:
    if prop.status != P_PROPOSED:
        raise ProposalError(f"Solo se aprueban propuestas en estado «{P_PROPOSED}»")
    issues = revalidate(db, prop)
    if issues:
        raise ProposalError("No se puede aprobar todavía:\n- " + "\n- ".join(issues))
    p = parse_payload(prop.payload or {})
    if p.intervencion == "delegar":
        agent = _create_draft_agent(db, prop, p, user) if p.modo == "nuevo" else _extend_agent(db, prop, p, user)
        prop.draft_agent_id = agent.id
        _apply_to_steps(db, prop, p, agent_id=agent.id)
    else:
        _apply_to_steps(db, prop, p)
    prop.decided_by_user_id = getattr(user, "id", None)
    prop.decided_at = datetime.utcnow()
    prop.decision_note = note
    _log(prop, P_APPROVED, _user_label(user), note)
    db.flush()
    return prop


def discard(db: Session, prop: TransformationProposal, user: Any, reason: str) -> TransformationProposal:
    if not (reason or "").strip():
        raise ProposalError("Indica el motivo del descarte")
    if prop.status in (P_MEASURED, P_DISCARDED):
        raise ProposalError("La propuesta ya está cerrada")
    if prop.draft_agent_id and prop.status in (P_SHADOW, P_HITL, P_HOTL):
        agent = db.get(Agent, prop.draft_agent_id)
        if agent is not None:
            agent.enabled = False
    _log(prop, P_DISCARDED, _user_label(user), reason)
    prop.decision_note = reason
    if prop.opportunity_id:
        opp = db.get(DiscoveryOpportunity, prop.opportunity_id)
        if opp is not None:
            opp.status, opp.discard_reason = OPP_DISCARDED, reason
    db.flush()
    return prop


def gate_check(db: Session, prop: TransformationProposal, to: str) -> list[str]:
    """Requisitos de cada puerta (se pueden saltar con ``forzar`` y nota, que queda en el historial)."""
    from app.services.case_service import review_metrics

    camp = db.get(DiscoveryCampaign, prop.campaign_id) if prop.campaign_id else None
    scope = (camp.scope if camp else {}) or {}
    issues: list[str] = []
    if to == P_SHADOW:
        ev = (db.query(TransformationEvaluation).filter(TransformationEvaluation.proposal_id == prop.id,
                                                        TransformationEvaluation.kind == "replay")
              .order_by(TransformationEvaluation.created_at.desc()).first())
        if ev is None:
            issues.append("Falta el replay sobre casos históricos")
        elif ev.verdict != "apto":
            issues.append(f"El último replay no es apto ({ev.verdict})")
    if to in (P_HITL, P_HOTL):
        agent = db.get(Agent, prop.draft_agent_id) if prop.draft_agent_id else None
        row = next((r for r in review_metrics(db) if agent and r.get("slug") == agent.slug), None)
        min_n = int(scope.get("sombra_min_revisados", 20 if to == P_HITL else 50))
        min_acc = float(scope.get("sombra_min_aceptacion", 0.9 if to == P_HITL else 0.95))
        if row is None or row["revisados"] < min_n:
            issues.append(f"Hacen falta al menos {min_n} resultados revisados en sombra "
                          f"({row['revisados'] if row else 0} hasta ahora)")
        elif (row["aceptacion"] or 0) < min_acc:
            issues.append(f"Aceptación {row['aceptacion']:.0%} por debajo de {min_acc:.0%}")
    return issues


def advance(db: Session, prop: TransformationProposal, user: Any, *, to: Optional[str] = None,
            note: Optional[str] = None, force: bool = False) -> TransformationProposal:
    if prop.status == P_PROPOSED:
        return approve(db, prop, user, note)
    expected = next_status(prop)
    to = to or expected
    if to is None or to != expected:
        raise ProposalError(f"Desde «{prop.status}» el siguiente paso es «{expected or '—'}»")
    if to == P_REPLAY:
        _log(prop, P_REPLAY, _user_label(user), note)
        db.flush()
        return prop
    issues = gate_check(db, prop, to)
    if issues and not force:
        raise ProposalError("No se cumple la puerta:\n- " + "\n- ".join(issues))
    if issues and force and not (note or "").strip():
        raise ProposalError("Para forzar la puerta hay que dejar una nota que lo justifique")
    p = parse_payload(prop.payload or {})
    agent = db.get(Agent, prop.draft_agent_id) if prop.draft_agent_id else None
    if to in LEVEL_BY_STATUS and agent is not None:
        tc = dict(agent.trigger_config or {})
        orq = dict(tc.get("orquestacion") or {})
        orq["revision"] = "nunca" if to == P_HOTL else "siempre"
        tc["orquestacion"] = orq
        agent.trigger_config = tc
        agent.enabled = True
        if to == P_SHADOW:
            from app.services.discovery.demo_flow import demo_deploy_date

            prop.deployed_at = demo_deploy_date(db, prop.campaign_id) or datetime.utcnow()
        if to in (P_HITL, P_HOTL) and agent.status == "prototipo":
            agent.status = "publicado"
        _apply_to_steps(db, prop, p, current_level=LEVEL_BY_STATUS[to])
        _set_opp(db, prop, OPP_DEPLOYED)
    if to == P_IMPLEMENTED:
        from app.services.discovery.demo_flow import demo_deploy_date

        prop.deployed_at = demo_deploy_date(db, prop.campaign_id) or datetime.utcnow()
        _set_opp(db, prop, OPP_DEPLOYED)
    if to == P_MEASURED:
        from app.services.discovery.evaluation import impact

        res = impact(db, prop)
        prop.kpis_medidos = res
        _set_opp(db, prop, OPP_MEASURED)
    _log(prop, to, _user_label(user), ("[forzado] " if issues else "") + (note or "") or None)
    db.flush()
    return prop


def _set_opp(db: Session, prop: TransformationProposal, status: str) -> None:
    if prop.opportunity_id:
        opp = db.get(DiscoveryOpportunity, prop.opportunity_id)
        if opp is not None:
            opp.status = status


def proposal_out(db: Session, prop: TransformationProposal, *, full: bool = False) -> dict[str, Any]:
    agent = db.get(Agent, prop.draft_agent_id) if prop.draft_agent_id else None
    out = {
        "id": prop.id, "codigo": prop.code, "titulo": prop.title, "intervencion": prop.intervention,
        "modo": prop.mode, "estado": prop.status, "siguiente": next_status(prop), "flujo": flow_for(prop),
        "bloqueo": prop.blocked_reason, "proceso_id": prop.process_id, "oportunidad_id": prop.opportunity_id,
        "campana_id": prop.campaign_id, "agente_borrador": {"slug": agent.slug, "nombre": agent.name,
                                                            "activo": agent.enabled, "estado": agent.status}
        if agent else None,
        "kpis_base": prop.kpis_base or {}, "kpis_objetivo": prop.kpis_objetivo or {},
        "kpis_medidos": prop.kpis_medidos or {}, "creada_por": prop.created_by,
        "creada": prop.created_at.isoformat() if prop.created_at else None,
        "desplegada": prop.deployed_at.isoformat() if prop.deployed_at else None,
    }
    if full:
        evs = (db.query(TransformationEvaluation).filter(TransformationEvaluation.proposal_id == prop.id)
               .order_by(TransformationEvaluation.created_at.desc()).all())
        out.update({
            "payload": prop.payload or {}, "historial": prop.history or [], "nota": prop.decision_note,
            "evaluaciones": [{"id": e.id, "tipo": e.kind, "casos": e.cases, "aceptacion": e.acceptance,
                              "veredicto": e.verdict, "nota": e.note, "metricas": e.metrics or {},
                              "creada": e.created_at.isoformat() if e.created_at else None} for e in evs],
        })
    return out


def diff_against_target(db: Session, prop: TransformationProposal) -> dict[str, Any]:
    """Qué cambia respecto al agente existente (solo «ampliar»)."""
    p = parse_payload(prop.payload or {})
    if p.ampliacion is None:
        return {"aplica": False}
    original = db.query(Agent).filter(Agent.slug == p.ampliacion.agente).first()
    if original is None:
        return {"aplica": True, "error": "El agente ya no existe"}
    have_tools = {tg.mcp_tool.slug for tg in original.mcp_tool_grants or [] if tg.mcp_tool}
    have_skills = {s.slug for s in original.skills}
    return {
        "aplica": True, "agente": original.slug, "nombre": original.name,
        "reglas": {"actuales": list(original.reglas or []), "nuevas": [r for r in p.ampliacion.reglas_añadir
                                                                        if r not in (original.reglas or [])]},
        "skills": {"actuales": sorted(have_skills), "nuevas": [s for s in p.ampliacion.skills_añadir if s not in have_skills]},
        "tools": {"actuales": sorted(have_tools), "nuevas": [t for t in p.ampliacion.mcp_tools_añadir if t not in have_tools]},
        "mision": {"actual": original.mission, "nueva": p.ampliacion.mision},
    }


__all__ = ["ProposalError", "parse_payload", "catalog_search", "draft_from_opportunity", "create_proposal",
           "approve", "advance", "discard", "proposal_out", "diff_against_target", "INTERVENTIONS", "P_IMPLEMENTED"]
