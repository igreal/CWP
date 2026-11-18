"""CWP10 · Ciclo de vida de digital workers (G1).

- ``agent_lifecycle``: etapa actual + riesgo (declarado y score vivo) por agente (1:1).
- ``agent_release``: snapshot inmutable de lo que se firma (misión, reglas, skills,
  conocimiento, grants MCP) + instructions_hash para la lectura forzada.
- ``release_gate``: la promoción entre etapas. Prerrequisitos verificados + firmas
  por líneas de defensa. Ninguna etapa se salta.
- ``release_signature``: cada firma nominal (negocio · cumplimiento · auditoría).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, String, Unicode, UnicodeText

from app.core.database import Base
from app.core.db_types import GUID, PortableJSON
from app.core.tenancy import TenantScoped

# Etapas del ciclo de vida (orden; retirado es terminal, accesible desde cualquiera)
STAGE_DEFINICION = "definicion"
STAGE_ANALISIS = "analisis"
STAGE_DISENO = "diseno"
STAGE_PRUEBAS = "pruebas"
STAGE_DESPLIEGUE = "despliegue"
STAGE_RETIRADO = "retirado"
STAGES = [STAGE_DEFINICION, STAGE_ANALISIS, STAGE_DISENO, STAGE_PRUEBAS, STAGE_DESPLIEGUE, STAGE_RETIRADO]

# Líneas de defensa que firman
LINE_NEGOCIO = "negocio"
LINE_CUMPLIMIENTO = "cumplimiento"
LINE_AUDITORIA = "auditoria"
DEFENSE_LINES = [LINE_NEGOCIO, LINE_CUMPLIMIENTO, LINE_AUDITORIA]

# Estados del gate
GATE_PENDIENTE = "pendiente"      # algún prerrequisito en rojo → no firmable (RN-CDV-02)
GATE_CUMPLIDO = "cumplido"        # prerrequisitos verdes → esperando firmas
GATE_FIRMADO = "firmado"          # todas las líneas requeridas firmadas
GATE_RECHAZADO = "rechazado"      # vuelta a la etapa anterior, release retirada

# Estado de la release
REL_CANDIDATA = "candidata"
REL_ACTIVA = "activa"
REL_RETIRADA = "retirada"
REL_RECHAZADA = "rechazada"

# Riesgo declarado (alineado EU AI Act)
RISK_MINIMO = "minimo"
RISK_LIMITADO = "limitado"
RISK_ALTO = "alto"
RISK_INACEPTABLE = "inaceptable"
RISK_LEVELS = [RISK_MINIMO, RISK_LIMITADO, RISK_ALTO, RISK_INACEPTABLE]


class AgentLifecycle(TenantScoped, Base):
    __tablename__ = "agent_lifecycle"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    stage = Column(String(24), nullable=False, default=STAGE_DEFINICION, index=True)
    risk_level = Column(String(24), nullable=True)           # declarado por humano
    risk_justification = Column(UnicodeText, nullable=True)  # obligatoria si risk_level=alto
    risk_score = Column(Float, nullable=False, default=0.0)  # vivo (telemetría)
    blocked = Column(Boolean, nullable=False, default=False)  # bloqueo por risk_score → re-gate
    stage_entered_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.now, nullable=False)


class AgentRelease(TenantScoped, Base):
    __tablename__ = "agent_release"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    version = Column(String(40), nullable=False)
    status = Column(String(20), nullable=False, default=REL_CANDIDATA, index=True)
    instructions_hash = Column(String(64), nullable=False)   # sha256 del snapshot → lectura forzada
    snapshot = Column(PortableJSON, nullable=False, default=dict)
    parent_id = Column(GUID(), ForeignKey("agent_release.id", ondelete="SET NULL"), nullable=True)
    created_by = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ReleaseGate(TenantScoped, Base):
    __tablename__ = "release_gate"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    release_id = Column(GUID(), ForeignKey("agent_release.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    from_stage = Column(String(24), nullable=False)
    to_stage = Column(String(24), nullable=False)
    state = Column(String(20), nullable=False, default=GATE_PENDIENTE, index=True)
    prerequisites = Column(PortableJSON, nullable=False, default=list)   # [{key,label,ok,detail}]
    required_lines = Column(PortableJSON, nullable=False, default=list)  # ['negocio','cumplimiento']
    opened_by = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ReleaseSignature(TenantScoped, Base):
    __tablename__ = "release_signature"

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    gate_id = Column(GUID(), ForeignKey("release_gate.id", ondelete="CASCADE"), nullable=False, index=True)
    line = Column(String(24), nullable=False)
    action = Column(String(16), nullable=False, default="firmado")  # firmado | rechazado
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_name = Column(Unicode(200), nullable=True)
    comment = Column(UnicodeText, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
