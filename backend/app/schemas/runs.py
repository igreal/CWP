from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, Field


class ProvideInputsIn(BaseModel):
    values: dict = Field(..., min_length=1)


class ResolveApprovalIn(BaseModel):
    verdict: str = Field(..., pattern="^(ok|no_ok)$")
    payload: Optional[Any] = None
    comment: Optional[str] = Field(None, max_length=1000)


class RunOut(BaseModel):
    id: str
    agent_slug: Optional[str] = None
    agent_name: Optional[str] = None
    agent_icon: Optional[str] = None
    correlation_id: str
    status: str
    waiting_on: Optional[dict] = None
    wake_at: Optional[datetime] = None
    turns_used: int
    max_turns: int
    dry_run: bool = False
    summary: Optional[str] = None
    result: Optional[dict] = None
    last_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    finished_at: Optional[datetime] = None


class RunStepOut(BaseModel):
    seq: int
    kind: str
    title: Optional[str] = None
    detail: Optional[dict] = None
    created_at: datetime


class RunApprovalOut(BaseModel):
    id: str
    key: str
    title: str
    context_html: Optional[str] = None
    requested_to: List[str] = []
    status: str
    verdict: Optional[str] = None
    payload: Optional[Any] = None
    # Referencias a ficheros del ciclo adjuntados por el agente (file_id, nombre, sha256…).
    attachments: Optional[List[dict]] = None
    decided_at: Optional[datetime] = None
    created_at: datetime


class RunFileOut(BaseModel):
    id: str
    filename: str
    content_type: str
    size_bytes: int
    sha256: str
    kind: str  # aportacion · producto · evidencia
    origin: str  # persona · agente
    source_path: Optional[str] = None
    context_key: Optional[str] = None
    step_seq: Optional[int] = None
    created_at: datetime
    purged_at: Optional[datetime] = None
    downloadable: bool = False
    # Tamaño no plausible para el tipo (xlsx < 4 KB, etc.). El panel lo pinta en rojo.
    suspicious: bool = False
    # Solo en la respuesta de subida: referencia lista para usar como valor en /inputs.
    ref: Optional[dict] = None


class RunDetailOut(RunOut):
    context: dict = {}
    steps: List[RunStepOut] = []
    approvals: List[RunApprovalOut] = []
    files: List[RunFileOut] = []


class TickOut(BaseModel):
    woken: int
