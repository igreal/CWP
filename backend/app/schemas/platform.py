from datetime import datetime

from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional

from app.schemas.knowledge import AgentKnowledgeGrantOut, AgentKnowledgeGrantUpdate


class McpToolOut(BaseModel):
    id: str
    slug: str
    name: str
    description: Optional[str] = None
    governance: str


class McpServerOut(BaseModel):
    slug: str
    name: str
    domain: Optional[str] = None
    accent: Optional[str] = None
    host: Optional[str] = None
    port: Optional[int] = None
    path: Optional[str] = None
    tls: bool
    status: str
    enabled: bool = True
    last_sync: Optional[str] = None
    simulated: bool
    tools: List[McpToolOut] = []


class McpServerCreate(BaseModel):
    slug: str
    name: str
    domain: Optional[str] = None
    accent: Optional[str] = None
    host: Optional[str] = None
    port: Optional[int] = None
    path: Optional[str] = "/sse"
    tls: bool = False
    enabled: bool = True
    simulated: bool = False


class McpServerUpdate(BaseModel):
    name: Optional[str] = None
    domain: Optional[str] = None
    accent: Optional[str] = None
    host: Optional[str] = None
    port: Optional[int] = None
    path: Optional[str] = None
    tls: Optional[bool] = None
    enabled: Optional[bool] = None
    simulated: Optional[bool] = None


class McpServerToggle(BaseModel):
    enabled: bool


class McpRuntimeOut(BaseModel):
    live_enabled: bool
    default_host: str
    servers_total: int
    servers_active: int
    servers_simulated: int
    tools_total: int
    tools_unclassified: int = 0


class McpToolGovernanceUpdate(BaseModel):
    governance: str


class McpToolGovernanceItem(BaseModel):
    slug: str
    governance: str


class McpToolsGovernanceBulkUpdate(BaseModel):
    items: List[McpToolGovernanceItem]


class McpToolsGovernanceBulkOut(BaseModel):
    tools: List[McpToolOut]
    updated: int


class SkillBriefOut(BaseModel):
    slug: str
    name: str
    version: str
    status: str
    summary: Optional[str] = None
    updated_at: Optional[str] = None
    area_id: Optional[str] = None
    area_path: Optional[str] = None
    area_name: Optional[str] = None


class ToolValidationOut(BaseModel):
    valid: List[str] = []
    orphan: List[str] = []


class SkillOut(SkillBriefOut):
    owner_user_id: Optional[str] = None
    owner: Optional[str] = None
    description: Optional[str] = None
    flujo: List[Any] = []
    reglas: List[Any] = []
    done_when: Dict[str, Any] = {}
    required_tools: List[Any] = []
    guardrails: List[Any] = []
    agent_slugs: List[str] = []
    history: List[Any] = []
    tool_validation: ToolValidationOut = ToolValidationOut()


class SkillCreate(BaseModel):
    slug: str
    name: str
    owner_user_id: Optional[str] = None
    owner: Optional[str] = None  # import legacy (email)
    summary: Optional[str] = None
    description: Optional[str] = None
    flujo: List[Any] = []
    reglas: List[Any] = []
    done_when: Optional[Dict[str, Any]] = None
    required_tools: List[Any] = []
    guardrails: List[Any] = []
    area_id: Optional[str] = None
    area_path: Optional[str] = None


class SkillImportItem(SkillCreate):
    """Item de import: mismo contrato que crear; al actualizar solo pisa lo presente."""

    name: Optional[str] = None  # obligatorio solo al crear


class SkillImportIn(BaseModel):
    skills: List[SkillImportItem]
    publish: bool = False


class SkillImportResultOut(BaseModel):
    slug: str
    action: str
    version: str
    status: str


class SkillImportOut(BaseModel):
    results: List[SkillImportResultOut] = []


class SkillUpdate(BaseModel):
    name: Optional[str] = None
    owner_user_id: Optional[str] = None
    owner: Optional[str] = None  # import legacy (email)
    summary: Optional[str] = None
    description: Optional[str] = None
    flujo: Optional[List[Any]] = None
    reglas: Optional[List[Any]] = None
    done_when: Optional[Dict[str, Any]] = None
    required_tools: Optional[List[Any]] = None
    guardrails: Optional[List[Any]] = None
    area_id: Optional[str] = None
    area_path: Optional[str] = None


class SkillAreaOut(BaseModel):
    id: str
    slug: str
    name: str
    path: str
    description: Optional[str] = None
    parent_id: Optional[str] = None
    sort_order: int = 0
    skill_count: Optional[int] = None
    child_count: Optional[int] = None
    updated_at: Optional[str] = None


class SkillAreaCreate(BaseModel):
    slug: str
    name: str
    description: Optional[str] = None
    parent_path: Optional[str] = None
    sort_order: int = 0


class SkillAreaUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    sort_order: Optional[int] = None


class SkillTreeEntryOut(BaseModel):
    kind: str
    name: str
    id: Optional[str] = None
    path: Optional[str] = None
    slug: Optional[str] = None
    description: Optional[str] = None
    version: Optional[str] = None
    status: Optional[str] = None
    summary: Optional[str] = None
    skill_count: Optional[int] = None
    child_count: Optional[int] = None
    updated_at: Optional[str] = None


class SkillTreeOut(BaseModel):
    path: str
    area: SkillAreaOut
    entries: List[SkillTreeEntryOut] = []


class CatalogRollback(BaseModel):
    version_index: int = 0


class AgentBriefOut(BaseModel):
    slug: str
    name: str
    icon: Optional[str] = None
    type: str
    mode: str
    status: str
    enabled: bool
    owner_user_id: Optional[str] = None
    owner: Optional[str] = None
    alcance: List[str] = []


class AgentMcpToolItem(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    allowed: bool
    governance: str = ""


class AgentMcpGrantOut(BaseModel):
    mcp_server_id: str
    mcp_slug: str
    mcp_name: str
    access_level: str
    server_enabled: bool
    granted: bool
    tools: List["AgentMcpToolItem"] = []


class AgentMcpGrantUpdate(BaseModel):
    mcp_slug: str
    access_level: str
    tool_ids: List[str] = []


class AgentResponseConfig(BaseModel):
    mode: Optional[str] = None
    show_trace_in_html: Optional[bool] = None
    presentation_tools: Optional[List[str]] = None
    presentation_bindings: Optional[dict[str, str]] = None
    # Kiril · Sonny: variante del avatar (0 = la que sale del slug)
    sonny_variante: Optional[int] = None


class AgentCreate(BaseModel):
    name: str
    icon: Optional[str] = None
    type: str = "own"
    mode: str = "reactive"
    owner_user_id: Optional[str] = None
    owner: Optional[str] = None  # import legacy (email); preferir owner_user_id
    alcance: List[str] = []
    mission: Optional[str] = None
    reglas: List[str] = []
    skill_slugs: List[str] = []
    knowledge_grants: List["AgentKnowledgeGrantUpdate"] = []
    mcp_grants: List[AgentMcpGrantUpdate] = []
    response_config: Optional[AgentResponseConfig] = None
    trigger_config: Optional[dict] = None
    checkpoint_config: Optional[dict] = None
    llm_deployment: Optional[str] = None
    enabled: bool = True


class AgentUpdate(BaseModel):
    name: Optional[str] = None
    icon: Optional[str] = None
    owner_user_id: Optional[str] = None
    owner: Optional[str] = None  # import legacy (email)
    alcance: Optional[List[str]] = None
    mission: Optional[str] = None
    reglas: Optional[List[str]] = None
    enabled: Optional[bool] = None
    skill_slugs: Optional[List[str]] = None
    knowledge_grants: Optional[List["AgentKnowledgeGrantUpdate"]] = None
    mcp_grants: Optional[List[AgentMcpGrantUpdate]] = None
    response_config: Optional[AgentResponseConfig] = None
    trigger_config: Optional[dict] = None
    checkpoint_config: Optional[dict] = None
    llm_deployment: Optional[str] = None


class AgentBundlePatchIn(BaseModel):
    text: str
    dry_run: bool = True


class AgentBundlePatchChangeOut(BaseModel):
    op: str
    target: str
    field: str
    before: Any = None
    after: Any = None
    status: str


class AgentBundlePatchOut(BaseModel):
    dry_run: bool
    applied: bool
    target_slug: str
    changes: List[AgentBundlePatchChangeOut] = []
    errors: List[str] = []


class AgentAccessGrant(BaseModel):
    principal_type: str
    principal_id: str
    level: str = "use"


class AgentAccessOut(AgentAccessGrant):
    id: str
    principal_label: str


class RolePickerOut(BaseModel):
    id: str
    name: str


class UserPickerOut(BaseModel):
    id: str
    email: str
    display_name: str


class AgentOut(AgentBriefOut):
    mission: Optional[str] = None
    reglas: List[str] = []
    response_config: dict = {}
    trigger_config: Optional[Any] = None
    checkpoint_config: Optional[Any] = None
    routing_users: List[str] = []
    skill_slugs: List[str] = []
    knowledge_grants: List["AgentKnowledgeGrantOut"] = []
    mcp_servers: List[str] = []
    mcp_grants: List[AgentMcpGrantOut] = []
    llm_deployment: Optional[str] = None


class PlatformRuntimeOut(BaseModel):
    mcp_live_enabled: bool
    chat_llm_enabled: bool
    mcp_tool_cache_enabled: bool
    mcp_tool_cache_ttl_seconds: int
    chat_llm_max_tool_rounds: int
    chat_llm_max_tools_per_round: int = 8
    chat_llm_max_tokens: int = 4000
    chat_llm_tool_result_max_chars: int = 16_000
    runs_max_rounds_per_advance: int = 20
    runs_max_rounds_per_advance_min: int = 3
    runs_max_rounds_per_advance_max: int = 50
    runs_default_max_turns: int = 30
    runs_control_reminder_rounds_before_limit: int = 2
    runs_control_text_only_extra_rounds: int = 1
    cycle_tool_result_max_chars: int = 80_000
    runs_close_grace_hours: int = 72
    knowledge_read_max_chars: int = 20_000
    azure_llm_configured: bool
    llm_provider: str = "azure"
    azure_openai_deployment: str = ""
    llm_known_deployments: List[str] = Field(default_factory=list)
    environment: str


class PlatformRuntimePatch(BaseModel):
    chat_llm_max_tool_rounds: int | None = None
    chat_llm_max_tools_per_round: int | None = None
    chat_llm_max_tokens: int | None = None
    chat_llm_tool_result_max_chars: int | None = None
    runs_max_rounds_per_advance: int | None = None
    runs_max_rounds_per_advance_min: int | None = None
    runs_max_rounds_per_advance_max: int | None = None
    runs_default_max_turns: int | None = None
    runs_control_reminder_rounds_before_limit: int | None = None
    runs_control_text_only_extra_rounds: int | None = None
    cycle_tool_result_max_chars: int | None = None
    runs_close_grace_hours: int | None = None
    knowledge_read_max_chars: int | None = None


class DashboardUsageTotalsOut(BaseModel):
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    estimated_cost: float = 0.0
    currency: str = "USD"
    avg_latency_ms: Optional[float] = None
    unpriced_calls: int = 0
    unpriced_deployments: List[str] = Field(default_factory=list)


class DashboardAgentUsageOut(BaseModel):
    agent_id: Optional[str] = None
    agent_name: str
    owner_user_id: Optional[str] = None
    llm_calls: int
    prompt_tokens: int
    completion_tokens: int
    estimated_cost: float
    cycles_completed: int
    cycles_failed: int
    cycles_escalated: int
    completion_rate: Optional[float] = None
    cost_per_completed: Optional[float] = None


class DashboardModelUsageOut(BaseModel):
    deployment: str
    llm_calls: int
    prompt_tokens: int
    completion_tokens: int
    estimated_cost: float


class DashboardOpsOut(BaseModel):
    cycles_open: int = 0
    cycles_completed: int = 0
    cycles_failed: int = 0
    cycles_escalated: int = 0
    cycles_aborted: int = 0
    approvals_pending: int = 0
    approvals_rejected: int = 0
    chat_sessions: int = 0


class DashboardDailyPointOut(BaseModel):
    date: str
    llm_calls: int
    estimated_cost: float


class DashboardSummaryOut(BaseModel):
    agents_total: int
    agents_enabled: int
    mcp_servers: int
    mcp_tools: int
    skills: int
    knowledge_areas: int
    period: str = "rolling"
    period_days: int = 7
    period_start: Optional[str] = None
    include_dry_run: bool = False
    usage: DashboardUsageTotalsOut = Field(default_factory=DashboardUsageTotalsOut)
    by_agent: List[DashboardAgentUsageOut] = Field(default_factory=list)
    by_model: List[DashboardModelUsageOut] = Field(default_factory=list)
    ops: DashboardOpsOut = Field(default_factory=DashboardOpsOut)
    daily: List[DashboardDailyPointOut] = Field(default_factory=list)


class LlmPriceVersionOut(BaseModel):
    id: str
    deployment: str
    input_per_1m: float
    output_per_1m: float
    cached_per_1m: Optional[float] = None
    currency: str
    effective_from: datetime
    effective_to: Optional[datetime] = None
    created_at: datetime
    active: bool


class LlmPriceVersionCreate(BaseModel):
    deployment: str
    input_per_1m: float
    output_per_1m: float
    cached_per_1m: Optional[float] = None
    currency: str = "USD"
