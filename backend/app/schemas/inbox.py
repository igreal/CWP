from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class InboxItemOut(BaseModel):
    id: str
    slug: str
    item_type: str
    agent_slug: Optional[str] = None
    agent_name: Optional[str] = None
    agent_icon: Optional[str] = None
    icon: Optional[str] = None
    icon_class: Optional[str] = None
    title: str
    description: Optional[str] = None
    when_label: Optional[str] = None
    correlation_id: str
    process_status: Optional[str] = None
    resolved: bool
    session_id: Optional[str] = None
    run_id: Optional[str] = None
    scope: Optional[dict] = None


class InboxCountsOut(BaseModel):
    total: int
    proc: int
    res: int
    approval: int = 0
    input: int = 0


class InboxSummaryOut(BaseModel):
    items: List[InboxItemOut]
    counts: InboxCountsOut


class ConsultableAgentOut(BaseModel):
    slug: str
    name: str
    icon: Optional[str] = None
    mode: str
    welcome_html: str
    suggestions: List[str]
    executable: bool = False


class MessageOut(BaseModel):
    id: str
    role: str
    content_html: str
    content_blocks: List[dict] = []
    trace: List[str] = []
    out_scope: bool = False
    created_at: datetime


class SessionFileOut(BaseModel):
    type: str = "file"
    file_id: str
    nombre: str
    size_bytes: Optional[int] = None
    content_type: Optional[str] = None


class SessionOut(BaseModel):
    id: str
    correlation_id: str
    agent_slug: str
    agent_name: str
    agent_icon: Optional[str] = None
    status: str
    asset_ctx: Optional[str] = None
    search_ctx: Optional[dict] = None
    messages: List[MessageOut] = []
    files: List[SessionFileOut] = []


class CreateSessionIn(BaseModel):
    agent_slug: str = Field(..., min_length=1)
    inbox_item_slug: Optional[str] = None


class SendMessageIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)


class SendMessageOut(BaseModel):
    user_message: MessageOut
    agent_message: MessageOut
    session: SessionOut


class AuditEventOut(BaseModel):
    id: str
    correlation_id: str
    actor_label: str
    action: str
    detail: Optional[str] = None
    result: str
    time_label: str
    created_at: datetime
