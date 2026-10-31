from datetime import datetime
from typing import Optional

from app.services.tenant_service import scope_users as _scope_users  # noqa: E402

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.logger import ErrorCodes, get_logger
from app.core.dependencies import (
    require_any_page_view,
    require_page_edit,
    require_page_view,
    require_superadmin,
    require_superadmin_with_csrf,
)
from app.core.security import sanitize_text
from app.core.sql_compat import ci_like
from app.models.agent import Agent
from app.models.role import Role
from app.models.user import User
from app.services.llm.foundry_client import llm_status, ping_llm
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.skill import Skill
from app.models.knowledge_area import KnowledgeArea
from app.schemas.platform import (
    AgentAccessGrant,
    AgentAccessOut,
    AgentBriefOut,
    AgentBundlePatchIn,
    AgentBundlePatchOut,
    AgentCreate,
    AgentOut,
    AgentUpdate,
    CatalogRollback,
    DashboardSummaryOut,
    LlmPriceVersionCreate,
    LlmPriceVersionOut,
    McpRuntimeOut,
    McpServerCreate,
    McpServerOut,
    McpServerToggle,
    McpServerUpdate,
    McpToolGovernanceUpdate,
    McpToolOut,
    McpToolsGovernanceBulkOut,
    McpToolsGovernanceBulkUpdate,
    PlatformRuntimeOut,
    PlatformRuntimePatch,
    SkillAreaCreate,
    SkillAreaOut,
    SkillAreaUpdate,
    SkillBriefOut,
    SkillCreate,
    SkillImportIn,
    SkillImportOut,
    SkillImportResultOut,
    SkillOut,
    SkillTreeOut,
    SkillUpdate,
    RolePickerOut,
    UserPickerOut,
)
from app.services import agent_catalog_service as agent_catalog
from app.services import mcp_catalog_service as mcp_catalog
from app.services import platform_catalog_service as catalog
from app.services import skill_area_service as skill_areas
from app.services.agent_config_audit import audit_agent_config
from app.services.agent_catalog_service import AgentDeleteBlockedError, is_archived

router = APIRouter()
logger = get_logger(__name__)


def _agent_brief(a: Agent) -> AgentBriefOut:
    return agent_catalog._agent_brief(a)


def _agent_full(a: Agent, db: Session) -> AgentOut:
    return agent_catalog.agent_to_out(a, agent_catalog.list_all_mcp_servers(db), db=db)


@router.get("/llm/status")
async def get_llm_status(_user=Depends(require_page_view("config"))):
    return llm_status()


@router.post("/mcp-cache/clear")
async def clear_mcp_cache(_user=Depends(require_page_edit("config"))):
    """Vacía cache Redis de tools MCP (tras cambios de schema o en pruebas)."""
    from app.services.mcp_tool_cache import clear_all_mcp_tool_cache

    deleted = clear_all_mcp_tool_cache()
    return {"ok": True, "deleted_keys": deleted}


def _llm_known_deployments() -> list[str]:
    from app.services.llm.agent_limits import known_llm_deployments

    return known_llm_deployments()


def _runtime_out(db: Session) -> PlatformRuntimeOut:
    from app.services.platform_runtime_settings import effective_map

    knobs = effective_map(db)
    return PlatformRuntimeOut(
        mcp_live_enabled=settings.MCP_LIVE_ENABLED,
        chat_llm_enabled=settings.CHAT_LLM_ENABLED,
        mcp_tool_cache_enabled=settings.MCP_TOOL_CACHE_ENABLED,
        mcp_tool_cache_ttl_seconds=settings.MCP_TOOL_CACHE_TTL_SECONDS,
        chat_llm_max_tool_rounds=knobs["chat_llm_max_tool_rounds"],
        chat_llm_max_tools_per_round=knobs["chat_llm_max_tools_per_round"],
        chat_llm_max_tokens=knobs["chat_llm_max_tokens"],
        chat_llm_tool_result_max_chars=knobs["chat_llm_tool_result_max_chars"],
        runs_max_rounds_per_advance=knobs["runs_max_rounds_per_advance"],
        runs_max_rounds_per_advance_min=knobs["runs_max_rounds_per_advance_min"],
        runs_max_rounds_per_advance_max=knobs["runs_max_rounds_per_advance_max"],
        runs_default_max_turns=knobs["runs_default_max_turns"],
        runs_control_reminder_rounds_before_limit=knobs["runs_control_reminder_rounds_before_limit"],
        runs_control_text_only_extra_rounds=knobs["runs_control_text_only_extra_rounds"],
        cycle_tool_result_max_chars=knobs["cycle_tool_result_max_chars"],
        runs_close_grace_hours=knobs["runs_close_grace_hours"],
        knowledge_read_max_chars=knobs["knowledge_read_max_chars"],
        azure_llm_configured=settings.azure_llm_configured,
        llm_provider=settings.llm_provider,
        azure_openai_deployment=(settings.AZURE_OPENAI_DEPLOYMENT or "").strip(),
        llm_known_deployments=_llm_known_deployments(),
        environment=settings.ENVIRONMENT,
    )


@router.get("/runtime", response_model=PlatformRuntimeOut)
async def platform_runtime(
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("config")),
):
    return _runtime_out(db)


@router.patch("/runtime", response_model=PlatformRuntimeOut)
async def patch_platform_runtime(
    payload: PlatformRuntimePatch,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("config")),
):
    from app.services.inbox_service import record_audit
    from app.services.platform_runtime_settings import PlatformRuntimeError, apply_overrides

    body = payload.model_dump(exclude_unset=True)
    if not body:
        return _runtime_out(db)
    try:
        apply_overrides(db, body, user_id=str(user.id))
    except PlatformRuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    changed = ", ".join(f"{k}={body[k]}" for k in sorted(body))
    record_audit(
        db,
        correlation_id=f"cfg-runtime-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        actor_type="user",
        actor_label=user.email,
        action="plataforma · ajustes de motor",
        detail=changed,
        result="OK",
        user_id=str(user.id),
    )
    db.commit()
    return _runtime_out(db)


@router.post("/llm/ping")
async def post_llm_ping(_user=Depends(require_page_view("config"))):
    """Prueba de conectividad con Azure AI Foundry (completión mínima)."""
    return ping_llm()


@router.get("/dashboard/summary", response_model=DashboardSummaryOut)
async def dashboard_summary(
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("dashboard")),
    days: int = Query(7, description="Ventana: 1, 7 o 30 días"),
    include_dry_run: bool = Query(False),
    period: str = Query("rolling", pattern="^(rolling|month)$", description="rolling (días) o month (mes natural)"),
):
    from app.services.dashboard_metrics_service import build_dashboard_summary

    try:
        return build_dashboard_summary(db, days=days, include_dry_run=include_dry_run, period=period)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "Error al agregar el centro de mando",
            ErrorCodes.DB_QUERY_ERROR,
            extra_data={"days": days},
            exc_info=exc,
        )
        raise HTTPException(status_code=500, detail="No se pudo cargar el centro de mando") from exc


@router.get("/llm-prices", response_model=list[LlmPriceVersionOut])
async def list_llm_prices(
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("config")),
):
    from app.services.llm.llm_usage_service import (
        ensure_default_llm_prices,
        list_price_versions,
        price_version_out,
    )

    created = ensure_default_llm_prices(db)
    if created:
        db.commit()
    return [price_version_out(row) for row in list_price_versions(db)]


@router.post("/llm-prices", response_model=LlmPriceVersionOut)
async def create_llm_price(
    payload: LlmPriceVersionCreate,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("config")),
):
    from app.services.llm.llm_usage_service import create_price_version, price_version_out

    try:
        row = create_price_version(
            db,
            deployment=sanitize_text(payload.deployment, 120),
            input_per_1m=Decimal(str(payload.input_per_1m)),
            output_per_1m=Decimal(str(payload.output_per_1m)),
            cached_per_1m=Decimal(str(payload.cached_per_1m)) if payload.cached_per_1m is not None else None,
            currency=sanitize_text(payload.currency, 3) or "USD",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    db.refresh(row)
    return price_version_out(row)


@router.post("/llm-prices/recalculate")
async def recalculate_llm_costs(
    deployment: str | None = Query(None, max_length=120),
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("config")),
):
    """Recalcula el coste estimado de los eventos con la tarifa vigente en su fecha."""
    from app.services.llm.llm_usage_service import recalculate_usage_costs

    updated = recalculate_usage_costs(db, deployment=sanitize_text(deployment, 120) if deployment else None)
    db.commit()
    return {"updated": updated}


@router.get("/roles/picker", response_model=list[RolePickerOut])
async def roles_picker(
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("agentes")),
):
    """Roles activos para asignar acceso a agentes (sin permiso de administración de roles)."""
    rows = (
        db.query(Role)
        .filter(Role.is_active == True)  # noqa: E712
        .order_by(Role.name)
        .all()
    )
    return [RolePickerOut(id=str(r.id), name=r.name) for r in rows]


@router.get("/users/picker/{user_id}", response_model=UserPickerOut)
async def user_picker_one(
    user_id: str,
    db: Session = Depends(get_db),
    _user=Depends(require_any_page_view(["agentes", "capacidades"])),
):
    from app.core.dependencies import validate_uuid

    validate_uuid(user_id, "user_id")
    user = (
        _scope_users(db.query(User))
        .filter(User.id == user_id, User.deleted_at.is_(None), User.is_active == True)  # noqa: E712
        .first()
    )
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return UserPickerOut(
        id=str(user.id),
        email=user.email,
        display_name=user.display_name or "",
    )


@router.get("/users/picker", response_model=list[UserPickerOut])
async def users_picker(
    q: Optional[str] = Query(None, max_length=100),
    limit: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
    _user=Depends(require_any_page_view(["agentes", "capacidades"])),
):
    """Usuarios activos para responsable de agente/capacidad y grants de acceso."""
    query = _scope_users(db.query(User)).filter(User.deleted_at.is_(None), User.is_active == True)  # noqa: E712
    if q:
        q = sanitize_text(q, max_length=100)
        query = query.filter(
            or_(
                ci_like(User.email, f"%{q}%"),
                ci_like(User.first_name, f"%{q}%"),
                ci_like(User.last_name, f"%{q}%"),
            )
        )
    users = query.order_by(User.email).limit(limit).all()
    return [
        UserPickerOut(
            id=str(u.id),
            email=u.email,
            display_name=u.display_name or "",
        )
        for u in users
    ]


@router.get("/agents", response_model=list[AgentBriefOut])
async def list_agents(
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("agentes")),
    include_archived: bool = Query(False),
):
    agents = agent_catalog.list_agents(db, include_archived=include_archived)
    return [_agent_brief(a) for a in agents]


@router.post("/agents", response_model=AgentOut, status_code=201)
async def create_agent(
    data: AgentCreate,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("agentes")),
):
    try:
        agent = agent_catalog.create_agent(db, data.model_dump(), creator=user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    audit_agent_config(
        db,
        action="Alta de agente",
        agent_id=agent.id,
        actor_label=user.email,
        slug=agent.slug,
        detail=f"slug={agent.slug}",
    )
    agent = agent_catalog.get_agent(db, agent.slug)
    return _agent_full(agent, db)


@router.get("/agents/{slug}", response_model=AgentOut)
async def get_agent(
    slug: str,
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("agentes")),
):
    agent = agent_catalog.get_agent(db, slug)
    if not agent:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    return _agent_full(agent, db)


@router.get("/agents/{slug}/export")
async def export_agent_bundle(
    slug: str,
    db: Session = Depends(get_db),
    _user=Depends(require_superadmin),
):
    """TXT con agente + skills + knowledge. Solo superadmin; para revisión/cirugía."""
    from app.services.agent_bundle_export import (
        bundle_content_disposition,
        bundle_download_filename,
        render_agent_bundle_txt,
    )

    agent = agent_catalog.get_agent(db, slug)
    if not agent:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    text = render_agent_bundle_txt(db, agent)
    filename = bundle_download_filename(agent.slug)
    return Response(
        content=text.encode("utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": bundle_content_disposition(filename)},
    )


@router.post("/agents/{slug}/bundle-patch", response_model=AgentBundlePatchOut)
async def post_agent_bundle_patch(
    slug: str,
    body: AgentBundlePatchIn,
    db: Session = Depends(get_db),
    user=Depends(require_superadmin_with_csrf),
):
    """Preview o apply de un CWP_AGENT_PATCH (agente + skills). Solo superadmin."""
    from app.services.agent_bundle_patch import (
        BundlePatchError,
        apply_bundle_patch,
        build_bundle_patch_plan,
        plan_to_out,
    )

    agent = agent_catalog.get_agent(db, slug)
    if not agent:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    if body.dry_run:
        plan = build_bundle_patch_plan(agent, body.text)
        if not plan.ok:
            raise HTTPException(status_code=400, detail=plan.errors)
        return AgentBundlePatchOut(**plan_to_out(plan, dry_run=True, applied=False))
    try:
        plan = apply_bundle_patch(db, agent, body.text, user)
    except BundlePatchError as exc:
        raise HTTPException(status_code=400, detail=exc.errors) from exc
    return AgentBundlePatchOut(**plan_to_out(plan, dry_run=False, applied=True))



def _is_super_admin(user) -> bool:
    if getattr(user, "is_superadmin", False):
        return True
    role = getattr(user, "role", None)
    return getattr(role, "name", "") == "super_admin"


@router.patch("/agents/{slug}", response_model=AgentOut)
async def update_agent(
    slug: str,
    data: AgentUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("agentes")),
):
    agent = agent_catalog.get_agent(db, slug)
    if not agent:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    from app.services.agent_access_service import user_can_edit_agent

    if not user_can_edit_agent(db, agent, user):
        raise HTTPException(status_code=403, detail="No tienes permiso para editar este agente")
    if is_archived(agent):
        raise HTTPException(
            status_code=400,
            detail="No se puede editar un agente archivado. Restáuralo primero.",
        )
    changed_fields = list(data.model_dump(exclude_unset=True).keys())
    if ("guardrails" in changed_fields or "reglas" in changed_fields) and not _is_super_admin(user):
        raise HTTPException(status_code=403,
            detail="Solo el super administrador puede modificar los guardarraíles")
    try:
        agent = agent_catalog.update_agent(db, agent, data.model_dump(exclude_unset=True))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if changed_fields:
        audit_agent_config(
            db,
            action="Actualización de agente",
            agent_id=agent.id,
            actor_label=user.email,
            slug=agent.slug,
            detail=f"campos: {', '.join(changed_fields)}",
        )
    agent = agent_catalog.get_agent(db, slug)
    return _agent_full(agent, db)


@router.post("/agents/{slug}/duplicate", response_model=AgentOut, status_code=201)
async def duplicate_agent(
    slug: str,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("agentes")),
):
    agent = agent_catalog.get_agent(db, slug)
    if not agent:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    try:
        copy = agent_catalog.duplicate_agent(db, agent, creator=user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    audit_agent_config(
        db,
        action="Duplicado de agente",
        agent_id=copy.id,
        actor_label=user.email,
        slug=copy.slug,
        detail=f"origen={slug}",
    )
    return _agent_full(copy, db)


@router.post("/agents/{slug}/archive", response_model=AgentOut)
async def archive_agent(
    slug: str,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("agentes")),
):
    agent = agent_catalog.get_agent(db, slug)
    if not agent:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    from app.services.agent_access_service import user_can_edit_agent

    if not user_can_edit_agent(db, agent, user):
        raise HTTPException(status_code=403, detail="No tienes permiso para archivar este agente")
    archived = agent_catalog.archive_agent(db, agent)
    audit_agent_config(
        db,
        action="Archivado de agente",
        agent_id=archived.id,
        actor_label=user.email,
        slug=slug,
        detail=f"slug={slug}",
    )
    return _agent_full(archived, db)


@router.post("/agents/{slug}/restore", response_model=AgentOut)
async def restore_agent(
    slug: str,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("agentes")),
):
    agent = agent_catalog.get_agent(db, slug)
    if not agent:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    from app.services.agent_access_service import user_can_edit_agent

    if not user_can_edit_agent(db, agent, user):
        raise HTTPException(status_code=403, detail="No tienes permiso para restaurar este agente")
    restored = agent_catalog.restore_agent(db, agent)
    audit_agent_config(
        db,
        action="Restauración de agente",
        agent_id=restored.id,
        actor_label=user.email,
        slug=slug,
        detail=f"slug={slug}",
    )
    return _agent_full(restored, db)


@router.delete("/agents/{slug}", status_code=204)
async def delete_agent(
    slug: str,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("agentes")),
):
    agent = agent_catalog.get_agent(db, slug)
    if not agent:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    from app.services.agent_access_service import user_can_edit_agent

    if not user_can_edit_agent(db, agent, user):
        raise HTTPException(status_code=403, detail="No tienes permiso para eliminar este agente")
    try:
        agent_catalog.delete_agent(db, agent)
    except AgentDeleteBlockedError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    audit_agent_config(
        db,
        action="Baja de agente",
        agent_id=None,
        actor_label=user.email,
        slug=slug,
        detail=f"slug={slug}",
    )


@router.get("/agents/{slug}/access", response_model=list[AgentAccessOut])
async def get_agent_access(
    slug: str,
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("agentes")),
):
    from app.services import agent_access_service as access_svc

    agent = agent_catalog.get_agent(db, slug)
    if not agent:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    return access_svc.access_to_out(db, access_svc.list_access(db, agent))


@router.put("/agents/{slug}/access", response_model=list[AgentAccessOut])
async def put_agent_access(
    slug: str,
    grants: list[AgentAccessGrant],
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("agentes")),
):
    from app.services import agent_access_service as access_svc

    agent = agent_catalog.get_agent(db, slug)
    if not agent:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    if not access_svc.user_can_edit_agent(db, agent, user):
        raise HTTPException(status_code=403, detail="No tienes permiso para editar el acceso de este agente")
    try:
        rows = access_svc.replace_access(db, agent, [g.model_dump() for g in grants])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return access_svc.access_to_out(db, rows)


@router.get("/mcp-servers/runtime", response_model=McpRuntimeOut)
async def mcp_runtime(
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("mcps")),
):
    servers = db.query(McpServer).all()
    active = sum(1 for s in servers if s.status == "activo")
    simulated = sum(1 for s in servers if s.simulated)
    return McpRuntimeOut(
        live_enabled=settings.MCP_LIVE_ENABLED,
        default_host=settings.MCP_DEFAULT_HOST,
        servers_total=len(servers),
        servers_active=active,
        servers_simulated=simulated,
        tools_total=db.query(McpTool).count(),
        tools_unclassified=db.query(McpTool).filter(
            ~McpTool.governance.in_(("read", "write", "external", "legacy"))
        ).count(),
    )


@router.get("/mcp-servers", response_model=list[McpServerOut])
async def list_mcp_servers(
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("mcps")),
):
    return mcp_catalog.list_mcp_servers_out(db)


@router.get("/mcp-servers/{slug}", response_model=McpServerOut)
async def get_mcp_server(
    slug: str,
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("mcps")),
):
    server = mcp_catalog.get_mcp_server(db, slug)
    if not server:
        raise HTTPException(status_code=404, detail="Conector MCP no encontrado")
    return mcp_catalog.mcp_server_to_out(server)


@router.post("/mcp-servers", response_model=McpServerOut, status_code=201)
async def create_mcp_server(
    data: McpServerCreate,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("mcps")),
):
    try:
        server = mcp_catalog.create_mcp_server(db, data.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    server = mcp_catalog.get_mcp_server(db, server.slug)
    return mcp_catalog.mcp_server_to_out(server)


@router.patch("/mcp-servers/{slug}", response_model=McpServerOut)
async def update_mcp_server(
    slug: str,
    data: McpServerUpdate,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("mcps")),
):
    server = mcp_catalog.get_mcp_server(db, slug)
    if not server:
        raise HTTPException(status_code=404, detail="Conector MCP no encontrado")
    server = mcp_catalog.update_mcp_server(db, server, data.model_dump(exclude_unset=True))
    server = mcp_catalog.get_mcp_server(db, server.slug)
    return mcp_catalog.mcp_server_to_out(server)


@router.post("/mcp-servers/{slug}/toggle", response_model=McpServerOut)
async def toggle_mcp_server(
    slug: str,
    body: McpServerToggle,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("mcps")),
):
    server = mcp_catalog.get_mcp_server(db, slug)
    if not server:
        raise HTTPException(status_code=404, detail="Conector MCP no encontrado")
    server = mcp_catalog.set_mcp_server_enabled(db, server, body.enabled)
    server = mcp_catalog.get_mcp_server(db, server.slug)
    return mcp_catalog.mcp_server_to_out(server)


@router.delete("/mcp-servers/{slug}", status_code=204)
async def delete_mcp_server(
    slug: str,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("mcps")),
):
    server = mcp_catalog.get_mcp_server(db, slug)
    if not server:
        raise HTTPException(status_code=404, detail="Conector MCP no encontrado")
    try:
        mcp_catalog.delete_mcp_server(db, server)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/mcp-servers/{slug}/ping")
async def ping_mcp_server(
    slug: str,
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("mcps")),
):
    """Prueba conectividad con un servidor MCP externo (SSE)."""
    server = mcp_catalog.get_mcp_server(db, slug)
    if not server:
        raise HTTPException(status_code=404, detail="Conector MCP no encontrado")
    return mcp_catalog.ping_mcp_server(db, server)


@router.patch("/mcp-servers/{slug}/tools", response_model=McpToolsGovernanceBulkOut)
async def update_mcp_tools_governance(
    slug: str,
    body: McpToolsGovernanceBulkUpdate,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("mcps")),
):
    """Clasifica varias tools del mismo conector en una sola petición."""
    server = mcp_catalog.get_mcp_server(db, slug)
    if not server:
        raise HTTPException(status_code=404, detail="Conector MCP no encontrado")
    try:
        tools = mcp_catalog.set_mcp_tools_governance(
            db,
            server,
            [(item.slug, item.governance) for item in body.items],
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Tool no encontrada: {exc.args[0]}") from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return McpToolsGovernanceBulkOut(
        tools=[mcp_catalog._tool_out(tool) for tool in tools],
        updated=len(tools),
    )


@router.patch("/mcp-servers/{slug}/tools/{tool_slug}", response_model=McpToolOut)
async def update_mcp_tool_governance(
    slug: str,
    tool_slug: str,
    body: McpToolGovernanceUpdate,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("mcps")),
):
    """Clasifica una tool (lectura / escritura interna / efecto externo / legado / sin clasificar)."""
    server = mcp_catalog.get_mcp_server(db, slug)
    if not server:
        raise HTTPException(status_code=404, detail="Conector MCP no encontrado")
    try:
        tool = mcp_catalog.set_mcp_tool_governance(db, server, tool_slug, body.governance)
    except KeyError:
        raise HTTPException(status_code=404, detail="Tool no encontrada") from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return McpToolOut(
        id=tool.id,
        slug=tool.slug,
        name=tool.name,
        description=tool.description,
        governance=tool.governance,
    )


@router.post("/mcp-servers/{slug}/discover", response_model=McpServerOut)
async def discover_mcp_server_tools(
    slug: str,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("mcps")),
):
    """Conecta al MCP, lista tools remotas y sincroniza el catálogo en CWP."""
    server = mcp_catalog.get_mcp_server(db, slug)
    if not server:
        raise HTTPException(status_code=404, detail="Conector MCP no encontrado")
    result = mcp_catalog.discover_mcp_tools(db, server)
    if not result.get("ok"):
        raise HTTPException(status_code=502, detail=result.get("error") or "No se pudo descubrir tools")
    server = mcp_catalog.get_mcp_server(db, slug)
    return mcp_catalog.mcp_server_to_out(server)


@router.get("/skill-areas", response_model=list[SkillAreaOut])
async def list_skill_areas(
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("capacidades")),
):
    return [SkillAreaOut(**row) for row in skill_areas.list_root_areas(db)]


@router.post("/skill-areas", response_model=SkillAreaOut)
async def create_skill_area(
    body: SkillAreaCreate,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("capacidades")),
):
    area = skill_areas.create_area(db, body.model_dump())
    return SkillAreaOut(**skill_areas.area_to_out(area, skill_count=0, child_count=0))


@router.get("/skill-areas/tree", response_model=SkillTreeOut)
async def get_skill_area_tree(
    path: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("capacidades")),
):
    return SkillTreeOut(**skill_areas.get_tree(db, path))


@router.patch("/skill-areas/{area_id}", response_model=SkillAreaOut)
async def update_skill_area(
    area_id: str,
    body: SkillAreaUpdate,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("capacidades")),
):
    area = skill_areas.update_area(db, area_id, body.model_dump(exclude_unset=True))
    return SkillAreaOut(**skill_areas.area_to_out(area))


@router.delete("/skill-areas/{area_id}", status_code=204)
async def delete_skill_area(
    area_id: str,
    db: Session = Depends(get_db),
    _user=Depends(require_page_edit("capacidades")),
):
    skill_areas.delete_area(db, area_id)


@router.get("/skills", response_model=list[SkillBriefOut])
async def list_skills(
    area_path: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("capacidades")),
):
    skills = catalog.list_skills(db, area_path=area_path)
    return [SkillBriefOut(**catalog.skill_to_brief(s)) for s in skills]


@router.post("/skills", response_model=SkillOut)
async def create_skill(
    body: SkillCreate,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("capacidades")),
):
    skill = catalog.create_skill(db, body.model_dump(), user)
    return SkillOut(**catalog.skill_to_out(skill, db))


@router.post("/skills/import", response_model=SkillImportOut)
async def import_skills(
    body: SkillImportIn,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("capacidades")),
):
    # exclude_unset: al actualizar, los campos ausentes del fichero no se tocan.
    results = catalog.import_skills(
        db,
        [item.model_dump(exclude_unset=True) for item in body.skills],
        user,
        publish=body.publish,
    )
    return SkillImportOut(results=[SkillImportResultOut(**r) for r in results])


@router.get("/skills/{slug}", response_model=SkillOut)
async def get_skill(
    slug: str,
    db: Session = Depends(get_db),
    _user=Depends(require_page_view("capacidades")),
):
    skill = catalog.get_skill(db, slug)
    return SkillOut(**catalog.skill_to_out(skill, db))


@router.patch("/skills/{slug}", response_model=SkillOut)
async def update_skill(
    slug: str,
    body: SkillUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("capacidades")),
):
    if "guardrails" in (body.model_dump(exclude_unset=True) or {}) and not _is_super_admin(user):
        raise HTTPException(status_code=403,
            detail="Solo el super administrador puede modificar los guardarraíles")
    skill = catalog.update_skill(db, slug, body.model_dump(exclude_unset=True), user)
    return SkillOut(**catalog.skill_to_out(skill, db))


@router.post("/skills/{slug}/publish", response_model=SkillOut)
async def publish_skill(
    slug: str,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("capacidades")),
):
    skill = catalog.publish_skill(db, slug, user)
    return SkillOut(**catalog.skill_to_out(skill, db))


@router.post("/skills/{slug}/archive", response_model=SkillOut)
async def archive_skill(
    slug: str,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("capacidades")),
):
    skill = catalog.archive_skill(db, slug, user)
    return SkillOut(**catalog.skill_to_out(skill, db))


@router.post("/skills/{slug}/rollback", response_model=SkillOut)
async def rollback_skill(
    slug: str,
    body: CatalogRollback,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("capacidades")),
):
    skill = catalog.rollback_skill(db, slug, body.version_index, user)
    return SkillOut(**catalog.skill_to_out(skill, db))


@router.delete("/skills/{slug}", status_code=204)
async def delete_skill(
    slug: str,
    db: Session = Depends(get_db),
    user=Depends(require_page_edit("capacidades")),
):
    catalog.delete_skill(db, slug, user)


# Los endpoints de conocimiento viven en app/api/knowledge.py: la base de
# conocimiento ya no es un catálogo SQL sino un grafo de documentos en Blob
# segmentado por áreas (ver knowledge_area_service / knowledge_storage).


# ─────────────────────────── automejora de agentes ───────────────────────────


class SelfImproveIn(BaseModel):
    cambio: dict = Field(default_factory=dict)
    razon: str = Field(default="", max_length=2000)


def _agent_or_404(db: Session, slug: str) -> Agent:
    a = agent_catalog.get_agent(db, slug)
    if a is None:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    return a


@router.post("/agents/{slug}/proponer-mejora", status_code=201)
def propose_self_improvement(slug: str, data: SelfImproveIn,
                             db: Session = Depends(get_db),
                             user=Depends(require_page_edit("agentes"))):
    """Propone un cambio de misión/skills del agente; va al inbox de su responsable."""
    from app.services.agent_self_review import propose_self_improvement as _propose

    agent = _agent_or_404(db, slug)
    if not data.cambio:
        raise HTTPException(status_code=400, detail="Falta el cambio propuesto")
    item = _propose(db, agent, change=data.cambio, rationale=data.razon,
                    by_user_id=str(user.id))
    db.commit()
    return {"id": str(item.id), "slug": item.slug, "estado": "pendiente"}


@router.get("/agents/{slug}/propuestas")
def list_self_proposals(slug: str, db: Session = Depends(get_db),
                        user=Depends(require_page_view("agentes"))):
    from app.models.inbox_item import InboxItem
    from app.services.agent_self_review import ITEM_TYPE

    agent = _agent_or_404(db, slug)
    items = (db.query(InboxItem)
             .filter(InboxItem.agent_id == agent.id, InboxItem.item_type == ITEM_TYPE)
             .order_by(InboxItem.created_at.desc()).limit(50).all())
    return [{"id": str(i.id), "titulo": i.title, "razon": i.description,
             "propuesta": (i.scope or {}).get("propuesta"), "resuelta": i.resolved,
             "estado": i.process_status, "fecha": i.created_at.isoformat()}
            for i in items]


@router.post("/propuestas/{item_id}/aplicar")
def apply_self_proposal(item_id: str, db: Session = Depends(get_db),
                        user=Depends(require_page_edit("agentes"))):
    """Aplica una propuesta de automejora aprobada (mission/skills del agente)."""
    from app.models.inbox_item import InboxItem
    from app.services.agent_self_review import apply_proposal

    item = db.get(InboxItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Propuesta no encontrada")
    try:
        agent = apply_proposal(db, item)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return {"ok": True, "agente": agent.slug}


@router.post("/propuestas/{item_id}/rechazar")
def reject_self_proposal(item_id: str, data: SelfImproveIn,
                         db: Session = Depends(get_db),
                         user=Depends(require_page_edit("agentes"))):
    from app.models.inbox_item import InboxItem
    from app.services.agent_self_review import reject_proposal

    item = db.get(InboxItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Propuesta no encontrada")
    try:
        reject_proposal(db, item, note=data.razon or None)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return {"ok": True}
