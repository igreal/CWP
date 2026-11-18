"""CWP Spider · Descubrimiento y Transformación.

La araña lee los sistemas de la empresa (correo, SharePoint/OneDrive, Jira, ficheros),
guarda **eventos sin contenido** con actores seudonimizados, reconstruye los procesos
reales y propone intervenciones sobre el mapa CWM. Todas las tablas son de empresa
(``TenantScoped`` + RLS, migración 024).

Diseño: ``docs/descubrimiento-transformacion.md``.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Unicode,
    UnicodeText,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import TenantScoped, DepartmentScoped


def _uuid() -> str:
    return str(uuid.uuid4())


# ─────────────────────────── estados y clases ───────────────────────────

CAMPAIGN_DRAFT = "borrador"
CAMPAIGN_RUNNING = "en_curso"
CAMPAIGN_PAUSED = "pausada"
CAMPAIGN_CONTINUOUS = "continua"
CAMPAIGN_CLOSED = "cerrada"
CAMPAIGN_ACTIVE = (CAMPAIGN_RUNNING, CAMPAIGN_CONTINUOUS)
CAMPAIGN_STATUSES = (CAMPAIGN_DRAFT, CAMPAIGN_RUNNING, CAMPAIGN_PAUSED, CAMPAIGN_CONTINUOUS, CAMPAIGN_CLOSED)

CONTENT_METADATA = "metadatos"
CONTENT_SAMPLE = "muestra"
CONTENT_FULL = "contenido"
CONTENT_LEVELS = (CONTENT_METADATA, CONTENT_SAMPLE, CONTENT_FULL)

SOURCE_KINDS = ("m365_mail", "sharepoint", "onedrive", "jira", "fs", "gmail", "demo")

CLASS_DELIVERABLE = "entregable"
CLASS_COORDINATION = "coordinacion"
CLASS_PRODUCTION = "produccion"
CLASS_STATE = "estado"
CLASS_NOISE = "ruido"
CLASSES = (CLASS_DELIVERABLE, CLASS_COORDINATION, CLASS_PRODUCTION, CLASS_STATE, CLASS_NOISE)

FINDING_KINDS = (
    "cuello",            # espera alta en una transición
    "sombra",            # paso oficial hecho fuera del sistema oficial
    "registro_tardio",   # el sistema oficial conoce el caso tarde
    "desvio",            # paso oficial omitido
    "retrabajo",         # bucles
    "handoff",           # demasiados traspasos entre unidades
    "herramienta_sombra",  # artefacto de producción paralelo (Excel de control…)
    "no_documentado",    # casos que no encajan en ningún proceso oficial
    "regresion",         # tras desplegar, un KPI empeora
)

OPP_DETECTED = "detectada"
OPP_PROPOSED = "propuesta"
OPP_DISCARDED = "descartada"
OPP_DEPLOYED = "desplegada"
OPP_MEASURED = "medida"

# Ciclo de vida de una propuesta (puertas humanas entre cada paso).
P_PROPOSED = "propuesta"
P_APPROVED = "aprobada"
P_REPLAY = "replay"
P_SHADOW = "sombra"
P_HITL = "hitl"
P_HOTL = "hotl"
P_MEASURED = "medida"
P_DISCARDED = "descartada"
PROPOSAL_FLOW = (P_PROPOSED, P_APPROVED, P_REPLAY, P_SHADOW, P_HITL, P_HOTL, P_MEASURED)

INTERVENTIONS = ("abandonar", "redisenar", "automatizar", "delegar", "mantener")


# ─────────────────────────── campaña y fuentes ───────────────────────────


class DiscoveryCampaign(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "discovery_campaigns"

    id = Column(GUID(), primary_key=True, default=_uuid)
    name = Column(Unicode(200), nullable=False)
    description = Column(UnicodeText, nullable=True)
    status = Column(String(20), nullable=False, default=CAMPAIGN_DRAFT, index=True)
    content_level = Column(String(20), nullable=False, default=CONTENT_METADATA)
    # {exclusiones, ventana, claves_correlacion, retencion_dias, presupuesto_tokens,
    #  ventana_caso_dias, puerta_calidad, min_etiquetas, umbral_precision}
    scope = Column(PortableJSON, nullable=False, default=dict)
    # {eipd_ref, aprobado_por, aprobado_en, informacion_plantilla, consulta_rlt, notas}
    legal = Column(PortableJSON, nullable=False, default=dict)
    # Reglas YAML del escalón 1 (texto); vacío = reglas por defecto.
    rules_yaml = Column(UnicodeText, nullable=True)
    # Modelo del escalón 2 entrenado con las etiquetas: {version, pesos, vocab, metricas, entrenado_en}
    classifier = Column(PortableJSON, nullable=False, default=dict)
    # Contadores y último análisis: {eventos, artefactos, casos, por_clase, calidad, ...}
    stats = Column(PortableJSON, nullable=False, default=dict)
    owner_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    case_id = Column(GUID(), ForeignKey("cases.id", ondelete="SET NULL"), nullable=True)
    tokens_used = Column(Integer, nullable=False, default=0)
    started_at = Column(DateTime, nullable=True)
    last_sync_at = Column(DateTime, nullable=True)
    last_analysis_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    sources = relationship("DiscoverySource", back_populates="campaign", cascade="all, delete-orphan",
                           order_by="DiscoverySource.created_at")


class DiscoverySource(TenantScoped, Base):
    __tablename__ = "discovery_sources"

    id = Column(GUID(), primary_key=True, default=_uuid)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(20), nullable=False)
    name = Column(Unicode(200), nullable=False)
    # Sin secretos: buzones, sitios, proyectos, rutas… (las credenciales van en tenant_integrations)
    config = Column(PortableJSON, nullable=False, default=dict)
    # deltaLink de Graph, fecha del último changelog de Jira, mtime máximo del FS…
    cursor = Column(PortableJSON, nullable=False, default=dict)
    status = Column(String(20), nullable=False, default="activa")
    items_seen = Column(Integer, nullable=False, default=0)
    last_sync_at = Column(DateTime, nullable=True)
    last_error = Column(UnicodeText, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    campaign = relationship("DiscoveryCampaign", back_populates="sources")


# ─────────────────────────── actores seudonimizados ───────────────────────────


class DiscoveryActor(TenantScoped, Base):
    __tablename__ = "discovery_actors"
    __table_args__ = (UniqueConstraint("tenant_id", "actor_hash", name="uq_discovery_actor_hash"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    pseudonym = Column(String(16), nullable=False)
    actor_hash = Column(String(64), nullable=False)
    # interno · externo · sistema
    kind = Column(String(12), nullable=False, default="interno")
    # Dominio del correo (no identifica a la persona; sirve para distinguir proveedores, clientes…)
    domain = Column(String(200), nullable=True)
    position_id = Column(GUID(), ForeignKey("org_positions.id", ondelete="SET NULL"), nullable=True, index=True)
    unit_id = Column(GUID(), ForeignKey("org_units.id", ondelete="SET NULL"), nullable=True, index=True)
    n_events = Column(Integer, nullable=False, default=0)
    first_seen = Column(DateTime, nullable=True)
    last_seen = Column(DateTime, nullable=True)


class DiscoveryActorKey(TenantScoped, Base):
    """Email y nombre cifrados. Solo se leen con el permiso DISCOVERY_REIDENTIFY (auditado)."""

    __tablename__ = "discovery_actor_keys"

    actor_id = Column(GUID(), ForeignKey("discovery_actors.id", ondelete="CASCADE"), primary_key=True)
    email_enc = Column(UnicodeText, nullable=True)
    display_enc = Column(UnicodeText, nullable=True)


# ─────────────────────────── artefactos, eventos y enlaces ───────────────────────────


class DiscoveryArtifact(TenantScoped, Base):
    __tablename__ = "discovery_artifacts"
    __table_args__ = (UniqueConstraint("tenant_id", "source_id", "external_id", name="uq_discovery_artifact_ext"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id = Column(GUID(), ForeignKey("discovery_sources.id", ondelete="CASCADE"), nullable=False, index=True)
    external_id = Column(String(400), nullable=False)
    # email · adjunto · fichero · issue · comentario
    kind = Column(String(20), nullable=False)
    title = Column(Unicode(400), nullable=True)  # redactado: sin direcciones ni teléfonos
    path = Column(Unicode(800), nullable=True)
    url = Column(Unicode(800), nullable=True)
    mime = Column(String(120), nullable=True)
    size = Column(Integer, nullable=True)
    content_hash = Column(String(128), nullable=True, index=True)
    version_count = Column(Integer, nullable=False, default=1)
    editor_count = Column(Integer, nullable=False, default=1)
    # biblioteca · bandeja · temporal · proyecto · sistema
    location_kind = Column(String(20), nullable=True)
    external_audience = Column(Boolean, nullable=False, default=False)
    thread_key = Column(String(300), nullable=True, index=True)
    parent_id = Column(GUID(), ForeignKey("discovery_artifacts.id", ondelete="SET NULL"), nullable=True, index=True)
    first_seen = Column(DateTime, nullable=True)
    last_modified = Column(DateTime, nullable=True)
    keys = Column(PortableJSON, nullable=False, default=list)       # claves de correlación encontradas
    features = Column(PortableJSON, nullable=False, default=dict)   # señales de clasificación
    meta = Column(PortableJSON, nullable=False, default=dict)       # estado Jira, etiquetas, cabeceras…
    clase = Column(String(16), nullable=True, index=True)
    clase_auto = Column(String(16), nullable=True)
    clase_confianza = Column(Float, nullable=True)
    # reglas · modelo · llm · humano
    clase_metodo = Column(String(12), nullable=True)
    clase_evidencias = Column(PortableJSON, nullable=False, default=list)
    content_ref = Column(Unicode(500), nullable=True)  # muestra de texto guardada (solo nivel ≥ muestra)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class DiscoveryEvent(TenantScoped, Base):
    __tablename__ = "discovery_events"
    __table_args__ = (UniqueConstraint("tenant_id", "artifact_id", "ts", "action", "actor_id",
                                       name="uq_discovery_event"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id = Column(GUID(), ForeignKey("discovery_sources.id", ondelete="CASCADE"), nullable=False)
    artifact_id = Column(GUID(), ForeignKey("discovery_artifacts.id", ondelete="CASCADE"), nullable=False, index=True)
    ts = Column(DateTime, nullable=False, index=True)
    actor_id = Column(GUID(), ForeignKey("discovery_actors.id", ondelete="SET NULL"), nullable=True, index=True)
    # envia · responde · reenvia · crea · edita · versiona · comparte · transiciona · comenta · asigna
    action = Column(String(16), nullable=False)
    recipients = Column(PortableJSON, nullable=False, default=list)  # ids de actores
    external = Column(Boolean, nullable=False, default=False)        # cruza la frontera de la empresa
    meta = Column(PortableJSON, nullable=False, default=dict)        # {de, a} en transiciones, carpeta…
    case_id = Column(GUID(), ForeignKey("discovery_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    activity_id = Column(GUID(), ForeignKey("discovery_activities.id", ondelete="SET NULL"), nullable=True, index=True)


class DiscoveryLink(TenantScoped, Base):
    __tablename__ = "discovery_links"
    __table_args__ = (UniqueConstraint("tenant_id", "from_artifact_id", "to_artifact_id", "kind",
                                       name="uq_discovery_link"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    from_artifact_id = Column(GUID(), ForeignKey("discovery_artifacts.id", ondelete="CASCADE"), nullable=False, index=True)
    to_artifact_id = Column(GUID(), ForeignKey("discovery_artifacts.id", ondelete="CASCADE"), nullable=False, index=True)
    # mismo_hash · version_de · adjunto_de · responde_a · referencia_url · menciona_clave
    kind = Column(String(20), nullable=False)
    weight = Column(Float, nullable=False, default=1.0)


# ─────────────────────────── procesos reconstruidos ───────────────────────────


class DiscoveryActivity(TenantScoped, Base):
    """Actividad de negocio: agrupa eventos equivalentes. La nombra el Analista (o una persona)."""

    __tablename__ = "discovery_activities"
    __table_args__ = (UniqueConstraint("tenant_id", "campaign_id", "key", name="uq_discovery_activity"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    key = Column(String(200), nullable=False)
    name = Column(Unicode(200), nullable=False)
    # correo · sharepoint · jira · ficheros
    system = Column(String(20), nullable=True)
    # paso oficial equivalente (org_process_steps.key) y su proceso
    process_id = Column(GUID(), ForeignKey("org_processes.id", ondelete="SET NULL"), nullable=True)
    step_key = Column(String(40), nullable=True)
    in_official_system = Column(Boolean, nullable=False, default=False)
    # motor · agente · humano
    named_by = Column(String(12), nullable=False, default="motor")
    n_events = Column(Integer, nullable=False, default=0)


class DiscoveryCase(TenantScoped, Base):
    __tablename__ = "discovery_cases"

    id = Column(GUID(), primary_key=True, default=_uuid)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    key = Column(Unicode(200), nullable=False)
    process_id = Column(GUID(), ForeignKey("org_processes.id", ondelete="SET NULL"), nullable=True, index=True)
    # Grupo de casos sin proceso oficial (p. ej. «alta-proveedor»)
    cluster = Column(String(120), nullable=True)
    start_ts = Column(DateTime, nullable=True)
    end_ts = Column(DateTime, nullable=True)
    n_events = Column(Integer, nullable=False, default=0)
    lead_time_s = Column(Integer, nullable=True)
    variant_id = Column(GUID(), ForeignKey("discovery_variants.id", ondelete="SET NULL"), nullable=True)
    activities = Column(PortableJSON, nullable=False, default=list)   # secuencia de nombres
    conformance = Column(PortableJSON, nullable=False, default=dict)  # {fitness, omitidos, extra, fuera_sistema}
    units = Column(PortableJSON, nullable=False, default=list)


class DiscoveryVariant(TenantScoped, Base):
    __tablename__ = "discovery_variants"

    id = Column(GUID(), primary_key=True, default=_uuid)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    process_id = Column(GUID(), ForeignKey("org_processes.id", ondelete="SET NULL"), nullable=True)
    cluster = Column(String(120), nullable=True)
    signature = Column(String(64), nullable=False)
    activities = Column(PortableJSON, nullable=False, default=list)
    frequency = Column(Integer, nullable=False, default=0)
    lead_time_p50 = Column(Integer, nullable=True)
    lead_time_p90 = Column(Integer, nullable=True)


class DiscoveryFinding(TenantScoped, Base):
    __tablename__ = "discovery_findings"

    id = Column(GUID(), primary_key=True, default=_uuid)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(24), nullable=False)
    process_id = Column(GUID(), ForeignKey("org_processes.id", ondelete="SET NULL"), nullable=True)
    cluster = Column(String(120), nullable=True)
    step_key = Column(String(40), nullable=True)
    activity = Column(Unicode(200), nullable=True)
    title = Column(Unicode(300), nullable=False)
    description = Column(UnicodeText, nullable=True)
    metrics = Column(PortableJSON, nullable=False, default=dict)
    evidence_case_ids = Column(PortableJSON, nullable=False, default=list)
    severity = Column(String(8), nullable=False, default="media")
    # abierto · descartado · convertido
    status = Column(String(12), nullable=False, default="abierto")
    # motor · agente · humano
    created_by = Column(String(12), nullable=False, default="motor")
    fingerprint = Column(String(200), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class DiscoveryOpportunity(TenantScoped, Base):
    __tablename__ = "discovery_opportunities"

    id = Column(GUID(), primary_key=True, default=_uuid)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    process_id = Column(GUID(), ForeignKey("org_processes.id", ondelete="SET NULL"), nullable=True)
    finding_ids = Column(PortableJSON, nullable=False, default=list)
    pattern = Column(String(40), nullable=False)
    title = Column(Unicode(300), nullable=False)
    description = Column(UnicodeText, nullable=True)
    steps = Column(PortableJSON, nullable=False, default=list)     # step keys afectados
    # {frecuencia, esfuerzo, regularidad, datos, riesgo} de 1 a 5, con su explicación
    factors = Column(PortableJSON, nullable=False, default=dict)
    score = Column(Float, nullable=False, default=0.0)
    suggested_intervention = Column(String(16), nullable=False, default="delegar")
    status = Column(String(12), nullable=False, default=OPP_DETECTED, index=True)
    discard_reason = Column(UnicodeText, nullable=True)
    fingerprint = Column(String(200), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class DiscoveryLabel(TenantScoped, Base):
    __tablename__ = "discovery_labels"
    __table_args__ = (UniqueConstraint("tenant_id", "artifact_id", name="uq_discovery_label"),)

    id = Column(GUID(), primary_key=True, default=_uuid)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    artifact_id = Column(GUID(), ForeignKey("discovery_artifacts.id", ondelete="CASCADE"), nullable=False)
    clase = Column(String(16), nullable=False)
    # Lo que decía el clasificador antes de la etiqueta: base de la medida de precisión.
    clase_auto = Column(String(16), nullable=True)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


# ─────────────────────────── transformación ───────────────────────────


class TransformationProposal(TenantScoped, Base):
    __tablename__ = "transformation_proposals"

    id = Column(GUID(), primary_key=True, default=_uuid)
    code = Column(String(24), nullable=False, index=True)
    campaign_id = Column(GUID(), ForeignKey("discovery_campaigns.id", ondelete="SET NULL"), nullable=True, index=True)
    opportunity_id = Column(GUID(), ForeignKey("discovery_opportunities.id", ondelete="SET NULL"), nullable=True)
    process_id = Column(GUID(), ForeignKey("org_processes.id", ondelete="SET NULL"), nullable=True)
    title = Column(Unicode(300), nullable=False)
    intervention = Column(String(16), nullable=False)
    mode = Column(String(10), nullable=True)  # nuevo · ampliar (solo con delegar)
    payload = Column(PortableJSON, nullable=False, default=dict)
    status = Column(String(16), nullable=False, default=P_PROPOSED, index=True)
    blocked_reason = Column(UnicodeText, nullable=True)
    target_agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    draft_agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    kpis_base = Column(PortableJSON, nullable=False, default=dict)
    kpis_objetivo = Column(PortableJSON, nullable=False, default=dict)
    kpis_medidos = Column(PortableJSON, nullable=False, default=dict)
    # [{de, a, por, en, nota}]
    history = Column(PortableJSON, nullable=False, default=list)
    decision_note = Column(UnicodeText, nullable=True)
    decided_by_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at = Column(DateTime, nullable=True)
    deployed_at = Column(DateTime, nullable=True)
    created_by = Column(String(12), nullable=False, default="motor")  # motor · agente · humano
    created_by_agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    case_id = Column(GUID(), ForeignKey("cases.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class TransformationEvaluation(TenantScoped, Base):
    __tablename__ = "transformation_evaluations"

    id = Column(GUID(), primary_key=True, default=_uuid)
    proposal_id = Column(GUID(), ForeignKey("transformation_proposals.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(12), nullable=False)  # replay · sombra · impacto
    cases = Column(Integer, nullable=False, default=0)
    acceptance = Column(Float, nullable=True)
    metrics = Column(PortableJSON, nullable=False, default=dict)
    verdict = Column(String(16), nullable=True)  # apto · no_apto · insuficiente
    note = Column(UnicodeText, nullable=True)
    created_by = Column(String(12), nullable=False, default="motor")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


DISCOVERY_TABLES = (
    "discovery_campaigns",
    "discovery_sources",
    "discovery_actors",
    "discovery_actor_keys",
    "discovery_activities",
    "discovery_variants",
    "discovery_cases",
    "discovery_artifacts",
    "discovery_events",
    "discovery_links",
    "discovery_findings",
    "discovery_opportunities",
    "discovery_labels",
    "transformation_proposals",
    "transformation_evaluations",
)
