"""Estado de las tareas programadas de los agentes (la definición vive en agent.trigger_config)."""
import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, UniqueConstraint, UnicodeText

from app.core.database import Base
from app.core.db_types import GUID
from app.core.tenancy import TenantScoped, DepartmentScoped


class AgentScheduleState(DepartmentScoped, TenantScoped, Base):
    __tablename__ = "agent_schedule_states"
    __table_args__ = (UniqueConstraint("tenant_id", "agent_id", "trigger_id", name="uq_agent_schedule_state"),)

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(GUID(), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    trigger_id = Column(String(80), nullable=False)
    last_fired_at = Column(DateTime, nullable=True)       # hora programada (UTC) de la última ejecución
    last_run_at = Column(DateTime, nullable=True)         # cuándo se ejecutó de verdad (también «ejecutar ahora»)
    last_status = Column(String(20), nullable=True)       # lanzada · ok · error · omitida
    last_error = Column(UnicodeText, nullable=True)
    last_session_id = Column(GUID(), nullable=True)
    # CWP 5.0: huella del último resultado de la tool vigilada (tareas de tipo evento MCP)
    cursor = Column(UnicodeText, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
