"""Instalación de un .cwpkg en una empresa: vista previa, merge versionado y reversión.

Cada elemento del paquete (departamento, agente, skill, área y documento de conocimiento,
conector MCP, canal, unidad, puesto, proceso…) tiene una clave natural y dos huellas que se
guardan al instalar:

- ``pkg``: huella del elemento tal como venía en el paquete;
- ``db``: huella del elemento tal como quedó en la base de datos tras instalarlo.

En la siguiente instalación (actualización o compra de otra versión) cada elemento se clasifica:

| situación                                              | acción por defecto |
|--------------------------------------------------------|--------------------|
| no existe                                              | **nuevo**: se crea |
| existe, pero no lo instaló el paquete                  | **existente**: se conserva |
| sin tocar por el cliente y el paquete lo cambia        | **actualizar** |
| sin tocar por el cliente y el paquete no lo cambia     | sin cambios |
| el cliente lo personalizó y el paquete no lo cambia    | **personalizado**: se conserva |
| el cliente lo personalizó y el paquete también cambia  | **conflicto**: se conserva lo del cliente |
| estaba en la versión anterior y ya no viene            | **retirado**: se conserva |

Con ``sobrescribir=True`` los «existente» y «conflicto» también se actualizan.

Nada se borra. Antes de aplicar se guarda un diario con el estado anterior de cada fila
tocada y de cada documento sobrescrito; ``rollback`` deja la empresa como estaba.
"""
from __future__ import annotations

import base64
import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable, Optional

from sqlalchemy import DateTime, or_
from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.core.tenancy import company_scope, mark_general, system_scope, tenant_scope
from app.models.agent import Agent, AgentMcpGrant, AgentMcpToolGrant
from app.models.agent_bus import BusChannel
from app.models.department import Department
from app.models.knowledge_area import AgentKnowledgeGrant, KnowledgeArea, RoleKnowledgeGrant
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.org import OrgPerson, OrgPersonAgent, OrgPosition, OrgProcess, OrgProcessStep, OrgUnit
from app.models.package import McpCatalogEntry, PackageInstall, PackageLicense, PackageRelease
from app.models.role import Role
from app.models.role_mcp_grant import RoleMcpGrant, RoleMcpToolGrant
from app.models.skill import Skill
from app.models.skill_area import SkillArea
from app.models.tenant import Tenant
from app.models.user import User
from app.services.cwpkg.plan import CompanyPlan, DeptPlan
from app.services.org_package_loader import ROL_OPERADOR, _clip

logger = get_logger(__name__)

NEW, EXISTING, UPDATE, SAME, CUSTOM, CONFLICT, RETIRED = (
    "nuevo", "existente", "actualizar", "sin_cambios", "personalizado", "conflicto", "retirado")
APPLY = {NEW, UPDATE}

MODELS: dict[str, Any] = {m.__name__: m for m in (
    Tenant, Department, Agent, Skill, SkillArea, KnowledgeArea, McpServer, McpTool, BusChannel,
    OrgUnit, OrgPosition, OrgPerson, OrgProcess, McpCatalogEntry,
)}


# ─────────────────────────── huellas ───────────────────────────


def _h(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _sha(text: str | bytes) -> str:
    data = text.encode("utf-8") if isinstance(text, str) else text
    return hashlib.sha256(data).hexdigest()[:32]


# ─────────────────────────── diario ───────────────────────────


def _jsonable(v: Any) -> Any:
    if isinstance(v, (datetime, date)):
        return {"__dt__": v.isoformat()}
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, uuid.UUID):
        return str(v)
    return v


def snapshot(row: Any) -> dict[str, Any]:
    out = {}
    for col in row.__table__.columns:
        out[col.key] = _jsonable(getattr(row, col.key, None))
    return out


def restore(row: Any, snap: dict[str, Any]) -> None:
    for col in row.__table__.columns:
        if col.key not in snap or col.primary_key:
            continue
        v = snap[col.key]
        if isinstance(v, dict) and "__dt__" in v:
            v = datetime.fromisoformat(v["__dt__"])
        elif isinstance(col.type, DateTime) and isinstance(v, str):
            v = datetime.fromisoformat(v)
        setattr(row, col.key, v)


@dataclass
class Ctx:
    db: Session
    tenant_id: str
    fingerprints_old: dict[str, dict[str, str]]
    overwrite: bool = False
    dry_run: bool = True
    items: list[dict[str, Any]] = field(default_factory=list)
    fingerprints: dict[str, dict[str, str]] = field(default_factory=dict)
    journal: list[dict[str, Any]] = field(default_factory=list)
    files_journal: list[dict[str, Any]] = field(default_factory=list)
    files_to_write: list[dict[str, Any]] = field(default_factory=list)
    seen: set[str] = field(default_factory=set)
    owner_email: Optional[str] = None

    def classify(self, key: str, pkg_hash: str, current: Optional[str]) -> str:
        fp = self.fingerprints_old.get(key)
        if current is None:
            return NEW
        if fp is None:
            return UPDATE if self.overwrite else EXISTING
        if current == fp.get("db"):
            return SAME if pkg_hash == fp.get("pkg") else UPDATE
        if pkg_hash == fp.get("pkg"):
            return CUSTOM
        return UPDATE if self.overwrite else CONFLICT

    def record(self, kind: str, key: str, label: str, action: str, *, dept: Optional[str] = None,
               detail: Optional[str] = None) -> None:
        self.seen.add(key)
        self.items.append({"tipo": kind, "clave": key, "nombre": label, "accion": action,
                           "departamento": dept, "detalle": detail})

    def inserted(self, row: Any) -> None:
        self.journal.append({"op": "insert", "model": type(row).__name__, "id": str(row.id)})

    def updating(self, row: Any, **rel: Any) -> None:
        self.journal.append({"op": "update", "model": type(row).__name__, "id": str(row.id),
                             "before": snapshot(row), "rel": rel or None})

    def keep(self, key: str, pkg_hash: str, db_hash: Optional[str]) -> None:
        """Conserva la huella anterior (o, si no la había, la del estado actual) sin aplicar."""
        old = self.fingerprints_old.get(key)
        if old:
            self.fingerprints[key] = old
        elif db_hash is not None:
            self.fingerprints[key] = {"pkg": "", "db": db_hash}

    def done(self, key: str, pkg_hash: str, db_hash: str) -> None:
        self.fingerprints[key] = {"pkg": pkg_hash, "db": db_hash}


# ─────────────────────────── proyecciones (estado comparable en BD) ───────────────────────────


def _dept_state(d: Department) -> dict[str, Any]:
    return {"name": d.name, "color": d.color, "label": d.label, "description": d.description}


def _mcp_state(db: Session, s: McpServer) -> dict[str, Any]:
    tools = db.query(McpTool).filter(McpTool.server_id == s.id).all()
    return {"name": s.name, "domain": s.domain, "host": s.host, "port": s.port, "path": s.path, "tls": s.tls,
            "simulated": s.simulated,
            "tools": sorted([t.slug, t.name, t.description or "", t.governance or ""] for t in tools)}


def _area_state(a: KnowledgeArea) -> dict[str, Any]:
    return {"name": a.name, "prefix": a.path_prefix, "description": a.description}


def _skill_area_state(db: Session, a: SkillArea) -> dict[str, Any]:
    parent = db.get(SkillArea, a.parent_id) if a.parent_id else None
    return {"name": a.name, "slug": a.slug, "parent": parent.path if parent else None}


def _skill_state(db: Session, s: Skill) -> dict[str, Any]:
    area = db.get(SkillArea, s.area_id) if s.area_id else None
    return {"name": s.name, "version": s.version, "status": s.status, "summary": s.summary,
            "description": s.description, "flujo": s.flujo or [], "reglas": s.reglas or [],
            "required_tools": s.required_tools or [], "area": area.path if area else None}


def _agent_state(db: Session, a: Agent) -> dict[str, Any]:
    grants = db.query(AgentMcpGrant).filter(AgentMcpGrant.agent_id == a.id).all()
    servers = {str(s.id): s.slug for s in db.query(McpServer).filter(
        McpServer.id.in_([g.mcp_server_id for g in grants])).all()} if grants else {}
    tool_rows = db.query(McpTool).join(AgentMcpToolGrant, AgentMcpToolGrant.mcp_tool_id == McpTool.id).filter(
        AgentMcpToolGrant.agent_id == a.id).all()
    tools_by_server: dict[str, list[str]] = {}
    for t in tool_rows:
        tools_by_server.setdefault(str(t.server_id), []).append(t.slug)
    kgrants = db.query(AgentKnowledgeGrant).filter(AgentKnowledgeGrant.agent_id == a.id).all()
    areas = {str(x.id): x.slug for x in db.query(KnowledgeArea).filter(
        KnowledgeArea.id.in_([g.area_id for g in kgrants])).all()} if kgrants else {}
    return {
        "name": a.name, "mission": a.mission, "reglas": a.reglas or [], "alcance": a.alcance or [],
        "trigger_config": a.trigger_config or {}, "llm": a.llm_deployment, "checkpoint": a.checkpoint_config or {},
        "owner": a.owner,
        "skills": sorted(s.slug for s in a.skills),
        "mcps": sorted([servers.get(str(g.mcp_server_id), "?"), g.access_level,
                        sorted(tools_by_server.get(str(g.mcp_server_id), []))] for g in grants),
        "knowledge": sorted(areas.get(str(g.area_id), "?") for g in kgrants),
    }


def _channel_state(c: BusChannel) -> dict[str, Any]:
    return {"name": c.name, "description": c.description, "subscribers": sorted(c.subscribers or []),
            "requires_approval": bool(c.requires_approval)}


def _unit_state(db: Session, u: OrgUnit) -> dict[str, Any]:
    parent = db.get(OrgUnit, u.parent_id) if u.parent_id else None
    return {"name": u.name, "kind": u.kind, "parent": parent.slug if parent else None, "description": u.description}


def _position_state(db: Session, p: OrgPosition) -> dict[str, Any]:
    unit = db.get(OrgUnit, p.unit_id) if p.unit_id else None
    boss = db.get(OrgPosition, p.reports_to_id) if p.reports_to_id else None
    resp = [{k: r.get(k) for k in ("text", "dara", "current_level", "target_level")} for r in p.responsibilities or []]
    return {"title": p.title, "unit": unit.slug if unit else None, "reports_to": boss.code if boss else None,
            "mission": p.mission, "description": p.description, "responsibilities": resp}


def _process_state(p: OrgProcess) -> dict[str, Any]:
    return {"name": p.name, "description": p.description, "tracking": p.tracking,
            "lanes": [{k: l.get(k) for k in ("key", "name", "kind")} for l in p.lanes or []],
            "steps": [[s.key, s.name, s.kind, s.lane_key, s.description, s.dara, s.target_level, s.sla,
                       s.skills or []] for s in sorted(p.steps, key=lambda x: x.position)]}


# ─────────────────────────── utilidades ───────────────────────────


def _storage():
    from app.services.knowledge_storage import get_knowledge_storage

    return get_knowledge_storage()


def _read_file(path: str) -> Optional[bytes]:
    try:
        st = _storage()
        return st.load(path) if st.exists(path) else None
    except Exception:  # noqa: BLE001
        return None


def _dq(db: Session, model, dept_id: Optional[str]):
    q = db.query(model)
    return q.filter(model.department_id.is_(None)) if dept_id is None else q.filter(model.department_id == dept_id)


# ─────────────────────────── pasos ───────────────────────────


def _step_tenant_branding(ctx: Ctx, cp: CompanyPlan, tenant: Tenant, *, new_tenant: bool = False) -> None:
    m = cp.manifest
    desired = {"logo": _sha(cp.logo_data_url or ""), "color": m.brand_color, "name": m.company_name}
    current = {"logo": _sha(tenant.logo or ""), "color": tenant.brand_color, "name": tenant.name}
    key = "empresa:marca"
    pkg_h = _h(desired)
    action = NEW if new_tenant else ctx.classify(key, pkg_h, _h(current))
    ctx.record("empresa", key, m.company_name or tenant.name, action)
    if action in APPLY and not ctx.dry_run:
        ctx.updating(tenant)
        if cp.logo_data_url:
            tenant.logo = cp.logo_data_url
        if m.brand_color:
            tenant.brand_color = m.brand_color
        if m.company_name:
            tenant.name = m.company_name[:200]
        ctx.db.flush()
        current = {"logo": _sha(tenant.logo or ""), "color": tenant.brand_color, "name": tenant.name}
        ctx.done(key, pkg_h, _h(current))
    else:
        ctx.keep(key, pkg_h, _h(current))


def _step_departments(ctx: Ctx, cp: CompanyPlan, *, new_tenant: bool) -> dict[str, Department]:
    db = ctx.db
    out: dict[str, Department] = {}
    existing = {d.slug: d for d in db.query(Department).filter(Department.tenant_id == ctx.tenant_id).all()}
    reuse_default = None
    if new_tenant:
        # Empresa recién creada por el paquete: el primer departamento ocupa el «General» vacío
        reuse_default = next((d for d in existing.values() if d.is_default), None)
    for i, dp in enumerate(cp.departments):
        s = dp.spec
        key = f"depto:{s.slug}"
        desired = {"name": s.name, "color": (s.color or "#3D5AFE").upper(), "label": s.label or s.name.upper()[:40],
                   "description": s.description}
        pkg_h = _h(desired)
        row = existing.get(s.slug)
        if row is None and reuse_default is not None and i == 0 and reuse_default.slug not in [x.spec.slug for x in cp.departments]:
            row = reuse_default
            if not ctx.dry_run:
                ctx.updating(row)
                row.slug = s.slug
            action = NEW
        else:
            action = ctx.classify(key, pkg_h, _h(_dept_state(row)) if row else None)
        ctx.record("departamento", key, s.name, action, dept=s.slug)
        if ctx.dry_run:
            if row is not None:
                out[s.slug] = row
            continue
        if action == NEW and row is None:
            row = Department(tenant_id=ctx.tenant_id, slug=s.slug, name=s.name, is_default=False, active=True,
                             sort_order=len(existing) + i, settings={})
            db.add(row)
            db.flush()
            ctx.inserted(row)
        elif action in APPLY and not (action == NEW and row is reuse_default):
            ctx.updating(row)
        if action in APPLY:
            row.name, row.color = s.name[:200], desired["color"]
            row.label, row.description = desired["label"], s.description
            db.flush()
            ctx.done(key, pkg_h, _h(_dept_state(row)))
        else:
            ctx.keep(key, pkg_h, _h(_dept_state(row)))
        out[s.slug] = row
    from app.core.tenancy import invalidate_department_cache

    invalidate_department_cache(ctx.tenant_id)
    return out


def _step_mcps(ctx: Ctx, cp: CompanyPlan) -> dict[str, McpServer]:
    """Conectores: catálogo común de la plataforma + instancia en la empresa (credenciales propias)."""
    db = ctx.db
    rows: dict[str, McpServer] = {}
    for m in cp.mcps:
        key = f"mcp:{m['slug']}"
        desired = {k: m.get(k) for k in ("name", "domain", "host", "port", "path", "tls", "simulated")}
        desired["tools"] = sorted([t["slug"], t["name"], t["description"] or "", t.get("governance") or ""]
                                  for t in m["tools"])
        pkg_h = _h(desired)
        row = db.query(McpServer).filter(McpServer.tenant_id == ctx.tenant_id, McpServer.slug == m["slug"]).first()
        action = ctx.classify(key, pkg_h, _h(_mcp_state(db, row)) if row else None)
        ctx.record("mcp", key, m["name"], action)
        if not ctx.dry_run:
            _catalog_upsert(db, m, cp.manifest.package_id)
            if action in APPLY:
                if row is None:
                    row = McpServer(tenant_id=ctx.tenant_id, slug=m["slug"], name=m["name"], status=m["status"])
                    db.add(row)
                    db.flush()
                    ctx.inserted(row)
                else:
                    ctx.updating(row, tools=[snapshot(t) for t in db.query(McpTool).filter(McpTool.server_id == row.id)])
                for k in ("name", "domain", "host", "port", "path", "tls", "simulated"):
                    setattr(row, k, m.get(k))
                row.status = m["status"]
                have = {t.slug: t for t in db.query(McpTool).filter(McpTool.server_id == row.id).all()}
                por_nombre = {t.name: t for t in have.values()}
                for t in m["tools"]:
                    # El descubrimiento en vivo crea slugs con guiones (backlog-resumen); el paquete usa el
                    # nombre (backlog_resumen). Se casa por slug o por nombre para no duplicar la tool.
                    tool = have.get(t["slug"]) or por_nombre.get(t["name"])
                    if tool is None:
                        db.add(McpTool(tenant_id=ctx.tenant_id, server_id=row.id, slug=t["slug"], name=t["name"],
                                       description=t["description"], governance=t.get("governance") or ""))
                    else:
                        tool.name, tool.description = t["name"], t["description"]
                        if t.get("governance"):
                            tool.governance = t["governance"]
                db.flush()
                ctx.done(key, pkg_h, _h(_mcp_state(db, row)))
            else:
                if row is not None:
                    _completar_tools(ctx, row, m["tools"])
                ctx.keep(key, pkg_h, _h(_mcp_state(db, row)) if row else None)
        if row is not None:
            rows[m["slug"]] = row
    return rows


def _completar_tools(ctx: Ctx, row: McpServer, tools_pkg: list[dict[str, Any]]) -> None:
    """Conector conservado (existente o en conflicto): aun así entran las tools nuevas del paquete con
    su clasificación, y las que sigan sin clasificar toman la del paquete. Nunca se cambia una
    clasificación ya puesta. Sin esto, cada actualización en modo fusión dejaba las tools nuevas
    «sin clasificar» (fail-closed: desactivadas para todos los agentes), porque el descubrimiento en
    vivo tras instalar cambia las descripciones y el conector queda siempre en conflicto."""
    db = ctx.db
    have = {t.slug: t for t in db.query(McpTool).filter(McpTool.server_id == row.id).all()}
    by_name = {t.name: t for t in have.values()}
    nuevas = [t for t in tools_pkg if t["slug"] not in have and t["name"] not in by_name]
    sin_clasificar = [
        (have.get(t["slug"]) or by_name.get(t["name"]), t) for t in tools_pkg
        if t.get("governance") and (have.get(t["slug"]) or by_name.get(t["name"])) is not None
        and not (have.get(t["slug"]) or by_name.get(t["name"])).governance
    ]
    if not nuevas and not sin_clasificar:
        return
    ctx.updating(row, tools=[snapshot(t) for t in have.values()])
    for t in nuevas:
        db.add(McpTool(tenant_id=ctx.tenant_id, server_id=row.id, slug=t["slug"], name=t["name"],
                       description=t["description"], governance=t.get("governance") or ""))
    for tool, t in sin_clasificar:
        tool.governance = t["governance"]
    db.flush()


def _catalog_upsert(db: Session, m: dict[str, Any], package_id: str) -> None:
    with system_scope():
        e = db.query(McpCatalogEntry).filter(McpCatalogEntry.slug == m["slug"]).first()
        if e is None:
            e = McpCatalogEntry(slug=m["slug"], name=m["name"], source_package=package_id, tools=[])
            db.add(e)
        e.name, e.domain, e.host, e.port, e.path = m["name"], m.get("domain"), m.get("host"), m.get("port"), m.get("path")
        e.tls, e.simulated = bool(m.get("tls")), bool(m.get("simulated"))
        known = {t["slug"]: t for t in (e.tools or [])}
        for t in m["tools"]:
            known[t["slug"]] = {k: t.get(k) for k in ("slug", "name", "description", "governance")}
        e.tools = sorted(known.values(), key=lambda t: t["slug"])
        db.flush()


def _upsert_area(ctx: Ctx, dept: Optional[Department], slug: str, name: str, prefix: str,
                 description: Optional[str], files: list[dict[str, Any]]) -> Optional[KnowledgeArea]:
    db = ctx.db
    did = str(dept.id) if dept else None
    scope = dept.slug if dept else "general"
    key = f"area:{scope}:{slug}"
    desired = {"name": name[:200], "prefix": prefix, "description": description}
    pkg_h = _h(desired)
    row = _dq(db, KnowledgeArea, did).filter(KnowledgeArea.tenant_id == ctx.tenant_id,
                                             KnowledgeArea.slug == slug).first()
    action = ctx.classify(key, pkg_h, _h(_area_state(row)) if row else None)
    ctx.record("conocimiento", key, name, action, dept=dept.slug if dept else None,
               detail="general de la empresa" if dept is None else None)
    if not ctx.dry_run:
        if action in APPLY:
            if row is None:
                clash = db.query(KnowledgeArea).filter(KnowledgeArea.tenant_id == ctx.tenant_id,
                                                       KnowledgeArea.path_prefix == prefix).first()
                if clash is not None:
                    ctx.items[-1].update(accion=EXISTING, detalle=f"la carpeta {prefix} ya la usa {clash.slug}")
                    return None
                row = KnowledgeArea(tenant_id=ctx.tenant_id, slug=slug, name=name[:200], path_prefix=prefix,
                                    description=description)
                if dept is None:
                    mark_general(row)
                else:
                    row.department_id = dept.id
                db.add(row)
                db.flush()
                ctx.inserted(row)
            else:
                ctx.updating(row)
                row.name, row.description = name[:200], description
                db.flush()
            ctx.done(key, pkg_h, _h(_area_state(row)))
        else:
            ctx.keep(key, pkg_h, _h(_area_state(row)) if row else None)
    for f in files:
        _file(ctx, f["path"], f["content"], dept)
    return row


def _file(ctx: Ctx, path: str, content: str, dept: Optional[Department]) -> None:
    key = f"doc:{path}"
    pkg_h = _sha(content)
    cur = _read_file(path)
    action = ctx.classify(key, pkg_h, _sha(cur) if cur is not None else None)
    if action != SAME:
        ctx.record("documento", key, path, action, dept=dept.slug if dept else None)
    else:
        ctx.seen.add(key)
    if ctx.dry_run:
        return
    if action in APPLY:
        ctx.files_journal.append({"path": path, "before_b64": base64.b64encode(cur).decode() if cur is not None else None})
        ctx.files_to_write.append({"path": path, "content": content})
        ctx.done(key, pkg_h, pkg_h)
    else:
        ctx.keep(key, pkg_h, _sha(cur) if cur is not None else None)


def _step_department(ctx: Ctx, dp: DeptPlan, dept: Optional[Department], mcp_rows: dict[str, McpServer],
                     general_area_ids: list[str]) -> None:
    db = ctx.db
    plan = dp.plan
    ds = dp.spec.slug
    did = str(dept.id) if dept else None
    if dept is None and not ctx.dry_run:
        raise RuntimeError(f"Departamento {ds} sin crear")

    # ── conocimiento del departamento
    files_by_prefix: dict[str, list[dict[str, Any]]] = {}
    for f in plan.files:
        a = next((a for a in plan.knowledge_areas if f["path"].startswith(a["prefix"])), None)
        files_by_prefix.setdefault(a["prefix"] if a else "", []).append(f)
    area_ids: dict[str, str] = {}
    for a in plan.knowledge_areas:
        if dept is None:
            _preview_only_area(ctx, ds, a, files_by_prefix.get(a["prefix"], []))
            continue
        row = _upsert_area(ctx, dept, a["slug"], a["name"], a["prefix"], f"Paquete {ctx_pkg(ctx)}",
                           files_by_prefix.get(a["prefix"], []))
        if row is not None:
            area_ids[a["slug"]] = str(row.id)

    # ── áreas de skills
    sa_ids: dict[str, str] = {}
    for a in plan.skill_areas:
        key = f"skillarea:{ds}:{a['path']}"
        desired = {"name": a["name"], "slug": a["slug"], "parent": a["parent"]}
        pkg_h = _h(desired)
        row = _dq(db, SkillArea, did).filter(SkillArea.path == a["path"]).first() if did else None
        action = ctx.classify(key, pkg_h, _h(_skill_area_state(db, row)) if row else None)
        if action != SAME:
            ctx.record("área de skills", key, a["name"], action, dept=ds)
        ctx.seen.add(key)
        if ctx.dry_run:
            continue
        if action in APPLY:
            if row is None:
                row = SkillArea(tenant_id=ctx.tenant_id, department_id=dept.id, slug=a["slug"], name=a["name"],
                                path=a["path"])
                db.add(row)
                db.flush()
                ctx.inserted(row)
            else:
                ctx.updating(row)
                row.name, row.slug = a["name"], a["slug"]
            row.parent_id = sa_ids.get(a["parent"] or "")
            db.flush()
            ctx.done(key, pkg_h, _h(_skill_area_state(db, row)))
        else:
            ctx.keep(key, pkg_h, _h(_skill_area_state(db, row)) if row else None)
        sa_ids[a["path"]] = str(row.id)

    # ── skills
    skill_rows: dict[str, Skill] = {}
    for s in plan.skills:
        key = f"skill:{ds}:{s['slug']}"
        desired = {k: s[k] for k in ("name", "version", "status", "summary", "description", "flujo", "reglas",
                                     "required_tools")}
        desired["area"] = s["area_path"]
        pkg_h = _h(desired)
        row = _dq(db, Skill, did).filter(Skill.slug == s["slug"]).first() if did else None
        action = ctx.classify(key, pkg_h, _h(_skill_state(db, row)) if row else None)
        ctx.record("skill", key, s["name"], action, dept=ds)
        if ctx.dry_run:
            continue
        if action in APPLY:
            if row is None:
                row = Skill(tenant_id=ctx.tenant_id, department_id=dept.id, slug=s["slug"], name=s["name"],
                            done_when={}, guardrails=[], history=[], owner=dp.org_name)
                db.add(row)
                db.flush()
                ctx.inserted(row)
            else:
                ctx.updating(row)
            for k in ("name", "version", "status", "summary", "description", "flujo", "reglas", "required_tools"):
                setattr(row, k, s[k])
            row.area_id = sa_ids.get(s["area_path"])
            db.flush()
            ctx.done(key, pkg_h, _h(_skill_state(db, row)))
        else:
            ctx.keep(key, pkg_h, _h(_skill_state(db, row)) if row else None)
        skill_rows[s["slug"]] = row
    if did and not ctx.dry_run:
        for row in _dq(db, Skill, did).all():
            skill_rows.setdefault(row.slug, row)

    # ── agentes
    users = _users_for(db, plan, ctx.owner_email)
    person_of_role: dict[str, list[dict[str, Any]]] = {}
    for p in plan.people:
        person_of_role.setdefault(p["position"], []).append(p)
    agent_rows: dict[str, Agent] = {}
    if did:
        for row in _dq(db, Agent, did).all():
            agent_rows[row.slug] = row
    agent_by_code: dict[str, Agent] = {}
    for a in plan.agents:
        key = f"agente:{ds}:{a['slug']}"
        desired = {
            "name": a["name"], "mission": a["mission"], "reglas": a["reglas"], "alcance": [a["area"]] if a["area"] else [],
            "trigger_config": a["trigger_config"], "llm": a["llm"], "checkpoint": a.get("checkpoint") or {},
            "owner": a["owner"], "skills": sorted(a["skills"]),
            "mcps": sorted([g["slug"], g["level"], sorted(g.get("tools") or [])] for g in a["mcps"]),
            "knowledge": sorted(set(a["knowledge_areas"])),
        }
        pkg_h = _h(desired)
        row = agent_rows.get(a["slug"])
        action = ctx.classify(key, pkg_h, _h(_agent_state(db, row)) if row else None)
        ctx.record("agente", key, a["name"], action, dept=ds)
        if ctx.dry_run:
            continue
        if action in APPLY:
            owner_person = (person_of_role.get(a["supervisor"]) or [None])[0]
            owner_user = users.get(((owner_person or {}).get("email") or "").lower()) or users.get(
                (plan.default_owner_email or ctx.owner_email or "").lower())
            if row is None:
                row = Agent(tenant_id=ctx.tenant_id, department_id=dept.id, slug=a["slug"], name=a["name"],
                            type="own", mode="reactive", status="prototipo", enabled=a["enabled"],
                            response_config={}, routing_users=[])
                db.add(row)
                db.flush()
                ctx.inserted(row)
            else:
                ctx.updating(row, **_agent_rel_snapshot(db, row))
            row.name, row.mission, row.reglas, row.owner = a["name"], a["mission"], a["reglas"], a["owner"]
            row.alcance = [a["area"]] if a["area"] else []
            row.trigger_config, row.llm_deployment = a["trigger_config"], a["llm"]
            row.checkpoint_config = a.get("checkpoint") or None
            if owner_user is not None and (row.owner_user_id is None or action == NEW):
                row.owner_user_id = owner_user.id
            row.skills = [skill_rows[s] for s in a["skills"] if s in skill_rows]
            _set_agent_grants(db, ctx, row, a, mcp_rows, area_ids, general_area_ids)
            db.flush()
            agent_rows[a["slug"]] = row
            ctx.done(key, pkg_h, _h(_agent_state(db, row)))
        else:
            ctx.keep(key, pkg_h, _h(_agent_state(db, row)) if row else None)
            if row is not None and general_area_ids:
                # El conocimiento general nuevo llega a todos los agentes (solo lectura)
                for gid in general_area_ids:
                    if not db.query(AgentKnowledgeGrant).filter(AgentKnowledgeGrant.agent_id == row.id,
                                                                AgentKnowledgeGrant.area_id == gid).first():
                        db.add(AgentKnowledgeGrant(tenant_id=ctx.tenant_id, agent_id=row.id, area_id=gid,
                                                   access_level="read"))
        if row is not None:
            agent_by_code[a["id"]] = row

    # ── canales del bus
    for c in plan.channels:
        key = f"canal:{ds}:{c['slug']}"
        desired = {"name": c["name"], "description": c.get("description"), "subscribers": sorted(c["subscribers"]),
                   "requires_approval": bool(c["requires_approval"])}
        pkg_h = _h(desired)
        row = _dq(db, BusChannel, did).filter(BusChannel.slug == c["slug"]).first() if did else None
        action = ctx.classify(key, pkg_h, _h(_channel_state(row)) if row else None)
        ctx.record("canal", key, c["name"], action, dept=ds)
        if ctx.dry_run:
            continue
        if action in APPLY:
            if row is None:
                row = BusChannel(tenant_id=ctx.tenant_id, department_id=dept.id, slug=c["slug"], name=c["name"],
                                 paused=False, subscribers=[])
                db.add(row)
                db.flush()
                ctx.inserted(row)
            else:
                ctx.updating(row)
            row.name, row.description = c["name"], c.get("description")
            row.subscribers, row.requires_approval = c["subscribers"], bool(c["requires_approval"])
            db.flush()
            ctx.done(key, pkg_h, _h(_channel_state(row)))
        else:
            ctx.keep(key, pkg_h, _h(_channel_state(row)) if row else None)

    # ── organigrama
    unit_rows: dict[str, OrgUnit] = {}
    for i, u in enumerate(plan.units):
        key = f"unidad:{ds}:{u['slug']}"
        parent_slug = next((x["slug"] for x in plan.units if x["key"] == u["parent"]), None)
        desired = {"name": u["name"], "kind": u["kind"], "parent": parent_slug, "description": u.get("description")}
        pkg_h = _h(desired)
        row = _dq(db, OrgUnit, did).filter(OrgUnit.slug == u["slug"]).first() if did else None
        action = ctx.classify(key, pkg_h, _h(_unit_state(db, row)) if row else None)
        if action != SAME:
            ctx.record("unidad", key, u["name"], action, dept=ds)
        ctx.seen.add(key)
        if ctx.dry_run:
            continue
        if action in APPLY:
            if row is None:
                row = OrgUnit(tenant_id=ctx.tenant_id, department_id=dept.id, slug=u["slug"], name=u["name"])
                db.add(row)
                db.flush()
                ctx.inserted(row)
            else:
                ctx.updating(row)
            row.name, row.kind, row.description = u["name"], u["kind"], u.get("description")
            row.parent_id = unit_rows[u["parent"]].id if u["parent"] in unit_rows else None
            row.sort_order = u.get("sort_order", i)
            db.flush()
            ctx.done(key, pkg_h, _h(_unit_state(db, row)))
        else:
            ctx.keep(key, pkg_h, _h(_unit_state(db, row)) if row else None)
        if row is not None:
            unit_rows[u["key"]] = row

    pos_rows: dict[str, OrgPosition] = {}
    unit_slug_of = {u["key"]: u["slug"] for u in plan.units}
    for p in plan.positions:
        key = f"puesto:{ds}:{p['code']}"
        resp = [{k: r.get(k) for k in ("text", "dara", "current_level", "target_level")} for r in p["responsibilities"]]
        desired = {"title": _clip(p["title"], 200), "unit": unit_slug_of.get(p["unit"]), "reports_to": p["reports_to"],
                   "mission": p["mission"], "description": p["description"], "responsibilities": resp}
        pkg_h = _h(desired)
        row = _dq(db, OrgPosition, did).filter(OrgPosition.code == p["code"]).first() if did else None
        action = ctx.classify(key, pkg_h, _h(_position_state(db, row)) if row else None)
        if action != SAME:
            ctx.record("puesto", key, p["title"], action, dept=ds)
        ctx.seen.add(key)
        if ctx.dry_run:
            continue
        if action in APPLY:
            if row is None:
                row = OrgPosition(tenant_id=ctx.tenant_id, department_id=dept.id, code=p["code"],
                                  title=_clip(p["title"], 200))
                db.add(row)
                db.flush()
                ctx.inserted(row)
            else:
                ctx.updating(row)
            row.title, row.mission, row.description = _clip(p["title"], 200), p["mission"], p["description"]
            row.unit_id = unit_rows[p["unit"]].id if p["unit"] in unit_rows else None
            row.responsibilities = [
                {"id": uuid.uuid4().hex[:12], "text": r["text"], "dara": r["dara"], "current_level": r["current_level"],
                 "target_level": r["target_level"],
                 "agent_id": str(agent_by_code[r["agent"]].id) if r.get("agent") in agent_by_code else None,
                 "dedicacion_pct": None}
                for r in p["responsibilities"]
            ]
            row.competencies, row.kpis, row.systems = p["competencies"], p["kpis"], p["systems"]
            row.sort_order = p["sort_order"]
            db.flush()
            pos_rows[p["code"]] = row
            ctx.fingerprints[key] = {"pkg": pkg_h, "db": "__pending__"}
        else:
            ctx.keep(key, pkg_h, _h(_position_state(db, row)) if row else None)
            if row is not None:
                pos_rows[p["code"]] = row
    if not ctx.dry_run:
        for p in plan.positions:
            row = pos_rows.get(p["code"])
            key = f"puesto:{ds}:{p['code']}"
            if row is None or ctx.fingerprints.get(key, {}).get("db") != "__pending__":
                continue
            row.reports_to_id = pos_rows[p["reports_to"]].id if p["reports_to"] in pos_rows else None
            db.flush()
            ctx.fingerprints[key]["db"] = _h(_position_state(db, row))
        # personas: solo se crean en puestos que no tienen a nadie (nunca se tocan las existentes)
        for i, person in enumerate(plan.people):
            pos = pos_rows.get(person["position"])
            if pos is None or db.query(OrgPerson).filter(OrgPerson.position_id == pos.id).first():
                continue
            user = users.get((person.get("email") or "").lower())
            row = OrgPerson(tenant_id=ctx.tenant_id, department_id=dept.id, full_name=_clip(person["name"], 200),
                            email=person.get("email"), position_id=pos.id, user_id=user.id if user else None,
                            sort_order=i)
            db.add(row)
            db.flush()
            ctx.inserted(row)
            for aid in person["agents"]:
                if aid in agent_by_code:
                    db.add(OrgPersonAgent(tenant_id=ctx.tenant_id, person_id=row.id, agent_id=agent_by_code[aid].id,
                                          relation="responsable"))
            ctx.record("persona", f"persona:{ds}:{person['position']}", person["name"], NEW, dept=ds)

    # ── procesos
    for i, pr in enumerate(plan.processes):
        key = f"proceso:{ds}:{pr['code']}"
        desired = {"name": pr["name"], "description": pr["description"], "tracking": pr.get("tracking"),
                   "lanes": [{k: l.get(k) for k in ("key", "name", "kind")} for l in pr["lanes"]],
                   "steps": [[s["key"], _clip(s["name"], 200), s["kind"], s["lane"], s.get("description"),
                              s.get("dara") if s["kind"] not in ("inicio", "fin") else None, s.get("target_level", 0),
                              s.get("sla"), s.get("skills") or []] for s in pr["steps"]]}
        pkg_h = _h(desired)
        row = _dq(db, OrgProcess, did).filter(OrgProcess.code == pr["code"]).first() if did else None
        action = ctx.classify(key, pkg_h, _h(_process_state(row)) if row else None)
        ctx.record("proceso", key, pr["name"], action, dept=ds)
        if ctx.dry_run:
            continue
        if action in APPLY:
            if row is None:
                row = OrgProcess(tenant_id=ctx.tenant_id, department_id=dept.id, code=pr["code"], name=pr["name"],
                                 status="activo", lanes=[])
                db.add(row)
                db.flush()
                ctx.inserted(row)
            else:
                ctx.updating(row, steps=[snapshot(s) for s in row.steps])
            owner_unit = next((p["unit"] for p in plan.positions if p["code"] == pr["owner"]), None)
            row.name, row.description, row.tracking = pr["name"], pr["description"], pr.get("tracking")
            row.unit_id = unit_rows[owner_unit].id if owner_unit in unit_rows else None
            row.owner_position_id = pos_rows[pr["owner"]].id if pr["owner"] in pos_rows else None
            row.sort_order = i
            row.lanes = [
                {"key": l["key"], "name": l["name"], "kind": l["kind"],
                 "position_id": str(pos_rows[l["position"]].id) if l.get("position") in pos_rows else None,
                 "agent_id": str(agent_by_code[l["agent"]].id) if l.get("agent") in agent_by_code else None}
                for l in pr["lanes"]
            ]
            row.steps = [
                OrgProcessStep(
                    tenant_id=ctx.tenant_id, position=j, key=s["key"], name=_clip(s["name"], 200), kind=s["kind"],
                    lane_key=s["lane"], description=s.get("description"),
                    dara=s.get("dara") if s["kind"] not in ("inicio", "fin") else None,
                    current_level=s.get("current_level", 0), target_level=s.get("target_level", 0),
                    agent_id=agent_by_code[s["agent"]].id if s.get("agent") in agent_by_code else None,
                    tools=[], skills=s.get("skills") or None, sla=s.get("sla"), duration_min=None, next=[],
                )
                for j, s in enumerate(pr["steps"])
            ]
            db.flush()
            ctx.done(key, pkg_h, _h(_process_state(row)))
        else:
            ctx.keep(key, pkg_h, _h(_process_state(row)) if row else None)

    # ── rol operador: lectura del conocimiento del departamento y de las tools que usan sus agentes
    if not ctx.dry_run and plan.grant_operador:
        role = db.query(Role).filter(Role.tenant_id == ctx.tenant_id, Role.name == ROL_OPERADOR).first()
        if role is not None:
            for area_id in list(area_ids.values()) + list(general_area_ids):
                if not db.query(RoleKnowledgeGrant).filter(RoleKnowledgeGrant.role_id == role.id,
                                                           RoleKnowledgeGrant.area_id == area_id).first():
                    db.add(RoleKnowledgeGrant(tenant_id=ctx.tenant_id, role_id=role.id, area_id=area_id,
                                              access_level="read"))
            used: dict[str, set[str]] = {}
            for a in plan.agents:
                for g in a["mcps"]:
                    used.setdefault(g["slug"], set()).update(g.get("tools") or [])
            for slug, tools in used.items():
                server = mcp_rows.get(slug)
                if server is None:
                    continue
                if not db.query(RoleMcpGrant).filter(RoleMcpGrant.role_id == role.id,
                                                     RoleMcpGrant.mcp_server_id == server.id).first():
                    db.add(RoleMcpGrant(tenant_id=ctx.tenant_id, role_id=role.id, mcp_server_id=server.id,
                                        access_level="custom"))
                for t in db.query(McpTool).filter(McpTool.server_id == server.id, McpTool.slug.in_(tools)).all():
                    if not db.query(RoleMcpToolGrant).filter(RoleMcpToolGrant.role_id == role.id,
                                                             RoleMcpToolGrant.mcp_tool_id == t.id).first():
                        db.add(RoleMcpToolGrant(tenant_id=ctx.tenant_id, role_id=role.id, mcp_tool_id=t.id))
            db.flush()


def ctx_pkg(ctx: Ctx) -> str:
    return getattr(ctx, "_pkg_label", "")


def _preview_only_area(ctx: Ctx, ds: str, a: dict[str, Any], files: list[dict[str, Any]]) -> None:
    key = f"area:{ds}:{a['slug']}"
    ctx.record("conocimiento", key, a["name"], NEW, dept=ds)
    for f in files:
        ctx.record("documento", f"doc:{f['path']}", f["path"], NEW, dept=ds)


def _users_for(db: Session, plan, owner_email: Optional[str]) -> dict[str, User]:
    emails = {p["email"].lower() for p in plan.people if p.get("email")}
    for e in (plan.default_owner_email, owner_email):
        if e:
            emails.add(e.lower())
    if not emails:
        return {}
    return {u.email.lower(): u for u in db.query(User).filter(User.email.in_(sorted(emails))).all()}


def _agent_rel_snapshot(db: Session, a: Agent) -> dict[str, Any]:
    return {
        "skills": [str(s.id) for s in a.skills],
        "mcp": [[str(g.mcp_server_id), g.access_level] for g in db.query(AgentMcpGrant).filter(AgentMcpGrant.agent_id == a.id)],
        "tools": [str(g.mcp_tool_id) for g in db.query(AgentMcpToolGrant).filter(AgentMcpToolGrant.agent_id == a.id)],
        "knowledge": [[str(g.area_id), g.access_level]
                      for g in db.query(AgentKnowledgeGrant).filter(AgentKnowledgeGrant.agent_id == a.id)],
    }


def _set_agent_grants(db: Session, ctx: Ctx, row: Agent, a: dict[str, Any], mcp_rows: dict[str, McpServer],
                      area_ids: dict[str, str], general_area_ids: list[str]) -> None:
    db.query(AgentMcpToolGrant).filter(AgentMcpToolGrant.agent_id == row.id).delete(synchronize_session=False)
    db.query(AgentMcpGrant).filter(AgentMcpGrant.agent_id == row.id).delete(synchronize_session=False)
    db.query(AgentKnowledgeGrant).filter(AgentKnowledgeGrant.agent_id == row.id).delete(synchronize_session=False)
    db.expire(row, ["mcp_grants", "mcp_tool_grants", "knowledge_grants"])
    for g in a["mcps"]:
        server = mcp_rows.get(g["slug"])
        if server is None:
            continue
        db.add(AgentMcpGrant(tenant_id=ctx.tenant_id, agent_id=row.id, mcp_server_id=server.id, access_level=g["level"]))
        if g.get("tools"):
            vistas: set[str] = set()
            for t in db.query(McpTool).filter(McpTool.server_id == server.id,
                                              or_(McpTool.slug.in_(g["tools"]), McpTool.name.in_(g["tools"]))).all():
                if str(t.id) in vistas:
                    continue
                vistas.add(str(t.id))
                db.add(AgentMcpToolGrant(tenant_id=ctx.tenant_id, agent_id=row.id, mcp_tool_id=t.id))
    ids = {area_ids[s] for s in a["knowledge_areas"] if s in area_ids} | set(general_area_ids)
    for aid in sorted(ids):
        db.add(AgentKnowledgeGrant(tenant_id=ctx.tenant_id, agent_id=row.id, area_id=aid, access_level="read"))


# ─────────────────────────── orquestación ───────────────────────────


def run(db: Session, cp: CompanyPlan, tenant: Optional[Tenant], *, dry_run: bool, overwrite: bool = False,
        owner_email: Optional[str] = None, new_tenant: bool = False) -> Ctx:
    """Vista previa (dry_run) o aplicación sobre la empresa. Sin commit."""
    tid = str(tenant.id) if tenant is not None else ""
    last = None
    if tenant is not None:
        with system_scope():
            last = (
                db.query(PackageInstall)
                .filter(PackageInstall.tenant_id == tid, PackageInstall.package_id == cp.manifest.package_id,
                        PackageInstall.status == "aplicado")
                .order_by(PackageInstall.created_at.desc())
                .first()
            )
    ctx = Ctx(db=db, tenant_id=tid, fingerprints_old=dict(last.fingerprints or {}) if last else {},
              overwrite=overwrite, dry_run=dry_run, owner_email=owner_email)
    ctx._pkg_label = f"{cp.manifest.package_id} {cp.manifest.version}"  # type: ignore[attr-defined]
    ctx.previous_version = last.version if last else None  # type: ignore[attr-defined]
    if tenant is None:
        # Empresa nueva: todo se crea
        ctx.record("empresa", "empresa:marca", cp.manifest.company_name or cp.manifest.company_slug or "", NEW)
        for dp in cp.departments:
            ctx.record("departamento", f"depto:{dp.spec.slug}", dp.spec.name, NEW, dept=dp.spec.slug)
        for m in cp.mcps:
            ctx.record("mcp", f"mcp:{m['slug']}", m["name"], NEW)
        for a in cp.general_areas:
            ctx.record("conocimiento", f"area:general:{a.slug}", a.name, NEW, detail="general de la empresa")
        for dp in cp.departments:
            _count_new(ctx, dp)
        return ctx
    with tenant_scope(tid), company_scope():
        _step_tenant_branding(ctx, cp, tenant, new_tenant=new_tenant)
        depts = _step_departments(ctx, cp, new_tenant=new_tenant)
        mcp_rows = _step_mcps(ctx, cp)
        general_ids: list[str] = []
        for a in cp.general_areas:
            row = _upsert_area(ctx, None, a.slug, a.name, a.prefix, a.description, a.files)
            if row is not None:
                general_ids.append(str(row.id))
        if dry_run:
            for a in cp.general_areas:
                existing = db.query(KnowledgeArea).filter(KnowledgeArea.tenant_id == tid,
                                                          KnowledgeArea.department_id.is_(None),
                                                          KnowledgeArea.slug == a.slug).first()
                if existing is not None:
                    general_ids.append(str(existing.id))
        for dp in cp.departments:
            _step_department(ctx, dp, depts.get(dp.spec.slug), mcp_rows, general_ids)
        for key, fp in ctx.fingerprints_old.items():
            if key not in ctx.seen:
                ctx.items.append({"tipo": key.split(":", 1)[0], "clave": key, "nombre": key.split(":")[-1],
                                  "accion": RETIRED, "departamento": None,
                                  "detalle": "ya no viene en el paquete; se conserva"})
                ctx.fingerprints.setdefault(key, fp)
    return ctx


def _count_new(ctx: Ctx, dp: DeptPlan) -> None:
    ds = dp.spec.slug
    p = dp.plan
    for a in p.knowledge_areas:
        ctx.record("conocimiento", f"area:{ds}:{a['slug']}", a["name"], NEW, dept=ds)
    for s in p.skills:
        ctx.record("skill", f"skill:{ds}:{s['slug']}", s["name"], NEW, dept=ds)
    for a in p.agents:
        ctx.record("agente", f"agente:{ds}:{a['slug']}", a["name"], NEW, dept=ds)
    for c in p.channels:
        ctx.record("canal", f"canal:{ds}:{c['slug']}", c["name"], NEW, dept=ds)
    for pr in p.processes:
        ctx.record("proceso", f"proceso:{ds}:{pr['code']}", pr["name"], NEW, dept=ds)


def summarize(ctx: Ctx) -> dict[str, Any]:
    by_action: dict[str, int] = {}
    by_type: dict[str, dict[str, int]] = {}
    for it in ctx.items:
        by_action[it["accion"]] = by_action.get(it["accion"], 0) + 1
        t = by_type.setdefault(it["tipo"], {})
        t[it["accion"]] = t.get(it["accion"], 0) + 1
    return {"acciones": by_action, "por_tipo": by_type}


def write_files(ctx: Ctx) -> int:
    st = _storage()
    for f in ctx.files_to_write:
        st.save(f["path"], f["content"].encode("utf-8"))
    return len(ctx.files_to_write)


# ─────────────────────────── reversión ───────────────────────────


def rollback(db: Session, inst: PackageInstall) -> dict[str, int]:
    """Deshace una instalación: borra lo creado y restaura lo modificado (y los documentos)."""
    from app.services.agent_catalog_service import delete_agent_rows

    if inst.status != "aplicado":
        raise ValueError("Esa instalación ya no está aplicada")
    newer = (
        db.query(PackageInstall)
        .filter(PackageInstall.tenant_id == inst.tenant_id, PackageInstall.package_id == inst.package_id,
                PackageInstall.status == "aplicado", PackageInstall.created_at > inst.created_at)
        .first()
    )
    if newer is not None:
        raise ValueError(f"Antes revierte la instalación posterior ({newer.version})")
    stats = {"borrados": 0, "restaurados": 0, "documentos": 0}
    blobs: list[str] = []
    with tenant_scope(str(inst.tenant_id)), company_scope():
        for entry in reversed(inst.journal or []):
            model = MODELS.get(entry["model"])
            if model is None:
                continue
            row = db.get(model, entry["id"])
            if entry["op"] == "insert":
                if row is None:
                    continue
                if isinstance(row, Agent):
                    blobs += delete_agent_rows(db, row)
                else:
                    _delete_dependents(db, row)
                    db.delete(row)
                db.flush()
                stats["borrados"] += 1
                continue
            if row is None:
                continue
            restore(row, entry.get("before") or {})
            rel = entry.get("rel") or {}
            if isinstance(row, Agent) and rel:
                _restore_agent_rel(db, row, rel)
            if isinstance(row, OrgProcess) and "steps" in rel:
                row.steps = []
                db.flush()
                steps = []
                for snap in rel["steps"]:
                    s = OrgProcessStep()
                    restore(s, snap)
                    s.id = snap.get("id")
                    steps.append(s)
                row.steps = steps
            if isinstance(row, McpServer) and "tools" in rel:
                keep = {t["id"] for t in rel["tools"]}
                for t in db.query(McpTool).filter(McpTool.server_id == row.id).all():
                    if str(t.id) not in keep:
                        db.delete(t)
                    else:
                        restore(t, next(x for x in rel["tools"] if x["id"] == str(t.id)))
            db.flush()
            stats["restaurados"] += 1
        db.flush()
        st = _storage()
        for f in reversed(inst.files_journal or []):
            try:
                if f.get("before_b64") is None:
                    if st.exists(f["path"]):
                        st.delete(f["path"])
                else:
                    st.save(f["path"], base64.b64decode(f["before_b64"]))
                stats["documentos"] += 1
            except Exception as exc:  # noqa: BLE001
                logger.warning("No se pudo restaurar un documento", extra_data={"path": f["path"], "error": str(exc)})
    inst.status = "revertido"
    inst.reverted_at = datetime.utcnow()
    db.flush()
    from app.core.tenancy import invalidate_department_cache

    invalidate_department_cache(str(inst.tenant_id))
    stats["blobs"] = len(blobs)
    return stats


def _delete_dependents(db: Session, row: Any) -> None:
    """Concesiones creadas junto a lo instalado (rol operador, agentes): se van con ello."""
    if isinstance(row, McpServer):
        tool_ids = [t.id for t in db.query(McpTool.id).filter(McpTool.server_id == row.id).all()]
        if tool_ids:
            db.query(RoleMcpToolGrant).filter(RoleMcpToolGrant.mcp_tool_id.in_(tool_ids)).delete(synchronize_session=False)
            db.query(AgentMcpToolGrant).filter(AgentMcpToolGrant.mcp_tool_id.in_(tool_ids)).delete(synchronize_session=False)
        db.query(RoleMcpGrant).filter(RoleMcpGrant.mcp_server_id == row.id).delete(synchronize_session=False)
        db.query(AgentMcpGrant).filter(AgentMcpGrant.mcp_server_id == row.id).delete(synchronize_session=False)
        db.query(McpTool).filter(McpTool.server_id == row.id).delete(synchronize_session=False)
        db.expire(row)
    elif isinstance(row, KnowledgeArea):
        db.query(RoleKnowledgeGrant).filter(RoleKnowledgeGrant.area_id == row.id).delete(synchronize_session=False)
        db.query(AgentKnowledgeGrant).filter(AgentKnowledgeGrant.area_id == row.id).delete(synchronize_session=False)
        db.expire(row)
    elif isinstance(row, OrgPerson):
        db.query(OrgPersonAgent).filter(OrgPersonAgent.person_id == row.id).delete(synchronize_session=False)
    elif isinstance(row, SkillArea):
        db.query(Skill).filter(Skill.area_id == row.id).update({Skill.area_id: None}, synchronize_session=False)
        db.query(SkillArea).filter(SkillArea.parent_id == row.id).update({SkillArea.parent_id: None},
                                                                          synchronize_session=False)
    elif isinstance(row, OrgUnit):
        db.query(OrgUnit).filter(OrgUnit.parent_id == row.id).update({OrgUnit.parent_id: None},
                                                                      synchronize_session=False)
    elif isinstance(row, OrgPosition):
        db.query(OrgPosition).filter(OrgPosition.reports_to_id == row.id).update({OrgPosition.reports_to_id: None},
                                                                                  synchronize_session=False)
    elif isinstance(row, Skill):
        from app.models.agent import agent_skills, skill_knowledge

        db.execute(agent_skills.delete().where(agent_skills.c.skill_id == row.id))
        db.execute(skill_knowledge.delete().where(skill_knowledge.c.skill_id == row.id))
        db.expire(row)


def _restore_agent_rel(db: Session, row: Agent, rel: dict[str, Any]) -> None:
    db.query(AgentMcpToolGrant).filter(AgentMcpToolGrant.agent_id == row.id).delete(synchronize_session=False)
    db.query(AgentMcpGrant).filter(AgentMcpGrant.agent_id == row.id).delete(synchronize_session=False)
    db.query(AgentKnowledgeGrant).filter(AgentKnowledgeGrant.agent_id == row.id).delete(synchronize_session=False)
    db.expire(row, ["mcp_grants", "mcp_tool_grants", "knowledge_grants"])
    tid = str(row.tenant_id)
    row.skills = [s for s in (db.get(Skill, sid) for sid in rel.get("skills") or []) if s is not None]
    for sid, level in rel.get("mcp") or []:
        db.add(AgentMcpGrant(tenant_id=tid, agent_id=row.id, mcp_server_id=sid, access_level=level))
    for tool_id in rel.get("tools") or []:
        db.add(AgentMcpToolGrant(tenant_id=tid, agent_id=row.id, mcp_tool_id=tool_id))
    for area_id, level in rel.get("knowledge") or []:
        db.add(AgentKnowledgeGrant(tenant_id=tid, agent_id=row.id, area_id=area_id, access_level=level))


def license_upsert(db: Session, tenant_id: str, package_id: str) -> PackageLicense:
    with system_scope():
        lic = db.query(PackageLicense).filter(PackageLicense.tenant_id == tenant_id,
                                              PackageLicense.package_id == package_id).first()
        if lic is None:
            lic = PackageLicense(tenant_id=tenant_id, package_id=package_id, status="activa", source="superadmin")
            db.add(lic)
        else:
            lic.status = "activa"
        db.flush()
    return lic


_ = (PackageRelease, Callable)
