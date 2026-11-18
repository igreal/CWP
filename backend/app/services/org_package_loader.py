"""Carga de un paquete de organización (formato Cognition Workers) en las tablas reales de CWP.

El paquete es una carpeta de .md con frontmatter (agentes DW-xx, roles HUM-xx, skills SK-*,
conectores MCP-*, conocimiento KB-*, procedimientos SOP-*). El kit de carga que lo acompaña
(`cwp_load.py`) sabe leerlo y validarlo; aquí se reutiliza ese parser y se traduce el
resultado al modelo de CWP:

| Paquete                         | CWP                                                     |
|---------------------------------|---------------------------------------------------------|
| Organización + organigrama      | Unidades (org_units) desde los subgrafos del organigrama|
| Roles humanos HUM-xx            | Puestos con job description + personas de config.yaml   |
| Digital workers DW-xx           | Agentes (prompt compilado, reglas, skills, MCP, KB)     |
|                                 | + responsabilidad delegada en el puesto supervisor      |
|                                 | + persona supervisora como responsable (CWM regla 1)    |
| Skills SK-*                     | Skills (resumen, flujo, reglas) en áreas por categoría  |
| MCP-*                           | Conectores MCP con sus tools (sin clasificar: fail-closed)|
| Conocimiento, SOP, plantillas   | Áreas de conocimiento en disco + grants por agente      |
| Procedimientos SOP-*            | Procesos con carriles y pasos                           |
| Tareas programadas              | trigger_config.programadas del agente (desactivadas)    |
| Canales de mensajería (3.2)     | Canales del bus con sus agentes suscritos (KB-ORG-05)   |

Todo lo de base de datos va en una transacción; los ficheros de conocimiento y la purga
de historiales se escriben solo después de confirmar.
"""
from __future__ import annotations

import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.models.agent_bus import BusChannel
from app.models.agent import Agent, AgentMcpGrant, AgentMcpToolGrant, agent_skills, skill_knowledge
from app.models.knowledge_area import AgentKnowledgeGrant, KnowledgeArea, RoleKnowledgeGrant
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.models.org import OrgPerson, OrgPersonAgent, OrgPosition, OrgProcess, OrgProcessStep, OrgUnit
from app.models.role import Role
from app.models.role_mcp_grant import RoleMcpGrant, RoleMcpToolGrant
from app.models.skill import Skill
from app.models.skill_area import SkillArea
from app.models.user import User

# N0 sombra · N1 HITL · N2 HOTL · N3 HOOTL  →  escala CWP 0-5
AUTONOMIA_A_NIVEL = {"N0": 2, "N1": 3, "N2": 4, "N3": 5}
MCP_CONSERVAR = {"utils"}  # conectores del propio compose: no son de la organización
AREAS_CONSERVAR = {"general"}  # área de conocimiento de la plataforma
ROL_OPERADOR = "operador"
_GOVERNANCE = {"read", "write", "external", "legacy"}
_LIMITES = {"max_tool_rounds", "max_tools_per_round", "max_tokens", "max_turns"}
_ID_RE = re.compile(r"\b(DW-\d\d|HUM-\d\d)\b")
_READISH = re.compile(r"(leer|buscar|consultar|lectura|listar|obtener|\bver\b|read)", re.I)
_EXTERNOS = re.compile(r"(cliente|centro|reclamante|colaborador|fot[oó]grafo|proveedor|aeat|anunciante)", re.I)


def slugify(value: str, sep: str = "-") -> str:
    value = unicodedata.normalize("NFD", value or "").encode("ascii", "ignore").decode()
    value = re.sub(r"[^a-zA-Z0-9]+", sep, value).strip(sep).lower()
    return value


def _plain(md: str) -> str:
    """Quita marcado inline (negritas, código) sin tocar el texto."""
    return re.sub(r"\*\*|`|\*", "", md or "").strip()


def _clip(text: str, n: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _bullets(md: str) -> list[str]:
    return [_plain(m.group(1)) for m in re.finditer(r"^\s*[-*]\s+(.+)$", md or "", re.M)]


def _numbered(md: str) -> list[str]:
    return [_plain(m.group(1)) for m in re.finditer(r"^\s*\d+\.\s+(.+)$", md or "", re.M)]


def parse_person(value: Any) -> Optional[dict[str, Optional[str]]]:
    """«Nombre <email>», «email» o «Nombre» → {name, email}."""
    if not value:
        return None
    raw = str(value).strip()
    m = re.match(r"^(.*?)\s*<([^>]+)>$", raw)
    if m:
        return {"name": m.group(1).strip() or m.group(2).split("@")[0], "email": m.group(2).strip().lower()}
    if "@" in raw:
        local = raw.split("@")[0]
        return {"name": local.replace(".", " ").title(), "email": raw.lower()}
    return {"name": raw, "email": None}


# ─────────────────────────── organigrama (mermaid) ───────────────────────────


def parse_organigrama(md: str) -> dict[str, Any]:
    """Subgrafos → unidades con sus miembros; aristas HUM → HUM/DW → dependencia."""
    units: list[dict[str, Any]] = []
    member_unit: dict[str, str] = {}
    current: Optional[dict[str, Any]] = None
    block = re.search(r"```mermaid\n(.*?)```", md or "", re.S)
    text = block.group(1) if block else ""
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r'^subgraph\s+(\w+)\s*\["?([^"\]]+)"?\]', s)
        if m:
            current = {"key": m.group(1), "name": m.group(2).strip(), "members": []}
            units.append(current)
            continue
        if s == "end":
            current = None
            continue
        if current is not None:
            for node in re.findall(r"\b(HUM\d\d|DW\d\d)\[", s):
                ident = f"{node[:-2]}-{node[-2:]}"
                current["members"].append(ident)
                member_unit[ident] = current["key"]
    reports: dict[str, str] = {}
    external: set[str] = set()
    for line in text.splitlines():
        m = re.match(r"^\s*(HUM\d\d|DW\d\d)\s*(-->|-\.[^.]*\.->)\s*(.+)$", line)
        if not m:
            continue
        boss = f"{m.group(1)[:-2]}-{m.group(1)[-2:]}"
        dotted = m.group(2) != "-->"
        for target in re.findall(r"\b(HUM\d\d|DW\d\d)\b", m.group(3)):
            tid = f"{target[:-2]}-{target[-2:]}"
            reports.setdefault(tid, boss)
            if dotted:
                external.add(tid)
    return {"units": units, "member_unit": member_unit, "reports": reports, "external": external}


# ─────────────────────────── procedimientos (SOP) ───────────────────────────


def _actor_lane(actor_text: str, fallback: Optional[str]) -> tuple[Optional[str], list[str]]:
    ids = _ID_RE.findall(actor_text or "")
    if ids:
        return ids[0], ids
    txt = _plain(actor_text or "").strip()
    if txt:
        return f"txt:{txt}", []
    return fallback, []


def _step_kind(name: str, lane: Optional[str]) -> str:
    low = name.lower()
    if lane and lane.startswith("HUM-"):
        return "aprobacion" if re.search(r"aprob|decisi|firma|valida", low) else "tarea"
    if re.search(r"^aprobaci|decisión humana", low):
        return "aprobacion"
    return "tarea"


def parse_sop(fm: dict[str, Any], body: str) -> list[dict[str, Any]]:
    """Tabla (# | Paso | Quién | Salida | Plazo) o lista numerada → procesos con pasos."""
    owner_dw = (_ID_RE.findall(str(fm.get("propietario") or "")) or [None])[0]
    approver = (re.findall(r"HUM-\d\d", str(fm.get("aprobador") or "")) or [None])[0]
    sections: list[tuple[str, str]] = []
    parts = re.split(r"^##\s+(.+)$", body, flags=re.M)
    if len(parts) > 1:
        head = parts[0]
        if re.search(r"^\s*(\||\d+\.)", head, re.M):
            sections.append(("", head))
        for i in range(1, len(parts), 2):
            sections.append((parts[i].strip(), parts[i + 1]))
    else:
        sections.append(("", body))

    procesos = []
    usable = [(t, s) for t, s in sections if re.search(r"^\s*(\|.*\|)|^\s*\d+\.\s", s, re.M)]
    for idx, (title, text) in enumerate(usable):
        steps: list[dict[str, Any]] = []
        table = [
            [c.strip() for c in ln.strip().strip("|").split("|")]
            for ln in text.splitlines()
            if ln.strip().startswith("|") and not re.match(r"^\|[\s\-:|]+\|$", ln.strip())
        ]
        if len(table) >= 2:
            header = [h.lower() for h in table[0]]

            def col(*names: str) -> Optional[int]:
                for n in names:
                    for i, h in enumerate(header):
                        if h.startswith(n):
                            return i
                return None

            c_name = col("paso", "acción", "accion")
            c_who = col("quién", "quien", "responsable")
            c_out = col("salida")
            c_sla = col("plazo", "día", "dia", "cuándo", "cuando")
            c_sk = col("skill")
            for row in table[1:]:
                if c_name is None or c_name >= len(row):
                    continue
                name = _plain(row[c_name])
                who = row[c_who] if c_who is not None and c_who < len(row) else ""
                lane, ids = _actor_lane(who, None) if who else (None, [])
                if lane is None:
                    ids = _ID_RE.findall(row[c_name])
                    hums = [i for i in ids if i.startswith("HUM-")]
                    if hums and re.search(r"decisi|aprob", name, re.I):
                        lane = hums[0]
                    elif approver and re.search(r"decisi[oó]n humana|^aprobaci", name, re.I):
                        lane = approver
                    else:
                        lane = next((i for i in ids if i.startswith("DW-")), None) or owner_dw
                steps.append(
                    {
                        "name": name,
                        "lane": lane,
                        "ids": ids,
                        "sla": _plain(row[c_sla]) if c_sla is not None and c_sla < len(row) else None,
                        "output": _plain(row[c_out]) if c_out is not None and c_out < len(row) else None,
                        "skills": re.findall(r"SK-[A-Z0-9-]+[A-Z0-9]", row[c_sk]) if c_sk is not None and c_sk < len(row) else [],
                    }
                )
        else:
            for item in re.finditer(r"^\s*\d+\.\s+(.+)$", text, re.M):
                raw = item.group(1)
                bold = re.match(r"\*\*(.+?)\*\*", raw)
                name = _plain(bold.group(1)) if bold else _plain(raw).split(":")[0]
                ids = _ID_RE.findall(raw)
                hums = [i for i in ids if i.startswith("HUM-")]
                if hums and re.search(r"aprob|decisi", name, re.I):
                    lane = hums[0]
                elif any(i.startswith("DW-") for i in ids):
                    lane = next(i for i in ids if i.startswith("DW-"))
                elif hums:
                    lane = hums[0]
                elif re.search(r"aprob", name, re.I) and approver:
                    lane = approver
                else:
                    lane = owner_dw
                steps.append({"name": name, "lane": lane, "ids": ids, "sla": None, "output": None, "detail": _plain(raw)})
        if not steps:
            continue
        # Reglas y notas: párrafos que no son tabla ni lista.
        notes = [
            _plain(p)
            for p in re.split(r"\n\s*\n", text)
            if p.strip() and not re.match(r"^\s*(\||\d+\.|#)", p.strip())
        ]
        suffix = f"-{chr(65 + idx)}" if len(usable) > 1 else ""
        procesos.append(
            {
                "code": f"{fm['id']}{suffix}",
                "name": f"{fm['nombre']}{f' · {title}' if title else ''}",
                "owner_dw": owner_dw,
                "approver": approver,
                "aprobador_texto": str(fm.get("aprobador") or ""),
                "notes": notes,
                "steps": steps,
                "tracking": fm.get("seguimiento") if idx == 0 and isinstance(fm.get("seguimiento"), dict) else None,
            }
        )
    return procesos


# ─────────────────────────── plan de carga ───────────────────────────


@dataclass
class Plan:
    org_id: str
    org_name: str
    org_slug: str
    units: list[dict[str, Any]] = field(default_factory=list)
    positions: list[dict[str, Any]] = field(default_factory=list)
    people: list[dict[str, Any]] = field(default_factory=list)
    agents: list[dict[str, Any]] = field(default_factory=list)
    skills: list[dict[str, Any]] = field(default_factory=list)
    skill_areas: list[dict[str, Any]] = field(default_factory=list)
    mcps: list[dict[str, Any]] = field(default_factory=list)
    knowledge_areas: list[dict[str, Any]] = field(default_factory=list)
    files: list[dict[str, Any]] = field(default_factory=list)
    processes: list[dict[str, Any]] = field(default_factory=list)
    channels: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    default_owner_email: Optional[str] = None
    purged_prefixes: list[str] = field(default_factory=list)
    purge_knowledge: bool = False
    grant_operador: bool = False

    def counts(self) -> dict[str, int]:
        return {
            "unidades": len(self.units),
            "puestos": len(self.positions),
            "personas": len(self.people),
            "agentes": len(self.agents),
            "skills": len(self.skills),
            "áreas de skills": len(self.skill_areas),
            "conectores MCP": len(self.mcps),
            "tools MCP": sum(len(m["tools"]) for m in self.mcps),
            "áreas de conocimiento": len(self.knowledge_areas),
            "documentos": len(self.files),
            "procesos": len(self.processes),
            "pasos de proceso": sum(len(p["steps"]) for p in self.processes),
            "canales de mensajería": len(self.channels),
            "tareas programadas": sum(len(a["trigger_config"].get("programadas", [])) for a in self.agents),
            "tools clasificadas": sum(1 for m in self.mcps for t in m["tools"] if t.get("governance")),
            "concesiones tool a tool": sum(len(g.get("tools") or []) for a in self.agents for g in a["mcps"]),
        }


_FOLDER_AREAS = {
    "00-organizacion": ("organizacion", "Organización y gobierno"),
    "01-agentes": ("agentes", "Fichas de digital workers"),
    "02-skills": ("skills", "Catálogo de skills"),
    "03-mcp": ("mcp", "Catálogo de conectores MCP"),
    "04-conocimiento": ("conocimiento", "Conocimiento de negocio"),
    "05-procedimientos": ("procedimientos", "Procedimientos (SOP)"),
    "06-plantillas": ("plantillas", "Plantillas"),
    "07-implantacion": ("implantacion", "Implantación"),
}


def _section(body: str, heading_regex: str) -> str:
    m = re.search(rf"^##\s+{heading_regex}.*?$", body, re.M)
    if not m:
        return ""
    rest = body[m.end():]
    n = re.search(r"^##\s+", rest, re.M)
    return (rest[: n.start()] if n else rest).strip()


def _agent_mcp_grant(r: dict[str, Any], mcp_tools: set[str], warnings: list[str], agent_id: str) -> dict[str, Any]:
    """Permisos de un agente sobre un MCP.

    Si los *scopes* de la ficha son nombres de tools del conector, la concesión es tool a tool
    (nivel «custom»): así se conceden también las de escritura o efecto externo, que «all» no cubre.
    Si no (scopes descriptivos como `facturas:*`), se mantiene el criterio anterior por servidor.
    """
    slug = slugify(r["mcp_id"])
    scopes = [re.sub(r"[^a-z0-9_.*-]+", "_", _plain(s).lower()).strip("_") for s in r["scopes"]]
    tools = [s for s in scopes if s in mcp_tools]
    if tools:
        unknown = [s for s in scopes if s not in mcp_tools]
        if unknown:
            warnings.append(f"{agent_id}: tools inexistentes en {r['mcp_id']}: {unknown}")
        return {"slug": slug, "level": "custom", "tools": sorted(set(tools))}
    return {"slug": slug, "level": "read" if all(_READISH.search(s) for s in r["scopes"]) else "all", "tools": []}


def build_plan(paq: Any, bundle: dict[str, Any], cfg: dict[str, Any]) -> Plan:
    org = bundle["organization"][0]
    org_slug = slugify(re.sub(r"^ORG-", "", org["id"], flags=re.I)) or slugify(org["name"])
    short = re.split(r"\s+[—–-]\s+", org["name"])[0].strip() or org["name"]
    plan = Plan(org_id=org["id"], org_name=short, org_slug=org_slug)
    plan.default_owner_email = (parse_person(cfg.get("responsable_por_defecto")) or {}).get("email")
    plan.purge_knowledge = bool(cfg.get("borrar_conocimiento_anterior", False))
    plan.grant_operador = bool(cfg.get("conceder_rol_operador", False))
    docs = paq.docs

    # ── unidades
    orga = parse_organigrama(docs.get("KB-ORG-02", ({}, "", None))[1])
    root_key = "raiz"
    plan.units.append(
        {"key": root_key, "slug": org_slug, "name": short, "kind": "direccion", "parent": None,
         "description": _clip(org["name"] + "\n\n" + (org.get("description") or ""), 2000)}
    )
    for i, u in enumerate(orga["units"]):
        plan.units.append(
            {"key": u["key"], "slug": f"{org_slug}-{slugify(u['name'])}"[:80], "name": u["name"], "kind": "area",
             "parent": root_key, "description": None, "sort_order": i + 1}
        )
    unit_of = orga["member_unit"]

    agents_by_id = {a["id"]: a for a in bundle["agent"]}
    humans = bundle["human_role"]
    humans_by_id = {h["id"]: h for h in humans}

    # ── puestos (roles humanos) con sus responsabilidades y las de sus DW
    supervised: dict[str, list[dict[str, Any]]] = {}
    for a in bundle["agent"]:
        supervised.setdefault(a["supervisor_role_id"], []).append(a)
    for i, h in enumerate(humans):
        hid = h["id"]
        desc = h.get("description") or ""
        resp = [
            {"text": _clip(b, 500), "dara": "mantener", "current_level": 0, "target_level": 0, "agent": None}
            for b in _bullets(desc)
        ]
        for a in sorted(supervised.get(hid, []), key=lambda x: x["id"]):
            fm, body, _ = docs[a["id"]]
            mision = _plain(_section(body, "Misión")).replace("\n", " ")
            resp.append(
                {
                    "text": _clip(f"{a['id']} · {a['name']}: {mision}" if mision else f"{a['id']} · {a['name']}", 500),
                    "dara": "delegar",
                    "current_level": 0,
                    "target_level": AUTONOMIA_A_NIVEL.get(a["autonomy_max"], 2),
                    "agent": a["id"],
                }
            )
        boss = orga["reports"].get(hid)
        plan.positions.append(
            {
                "code": hid,
                "title": h["name"],
                "unit": unit_of.get(hid) or root_key,
                "reports_to": boss if boss in humans_by_id else None,
                "mission": _clip(_bullets(desc)[0], 1000) if _bullets(desc) else None,
                "description": re.sub(r"\*\*|`", "", desc).strip() or None,
                "responsibilities": resp,
                "competencies": [],
                "kpis": [],
                "systems": [],
                "external": h.get("external") or hid in orga["external"],
                "sort_order": i,
            }
        )
        person = parse_person(h.get("assigned_user"))
        if person:
            plan.people.append({**person, "position": hid, "agents": [a["id"] for a in supervised.get(hid, [])]})
        else:
            if supervised.get(hid):
                plan.warnings.append(f"{hid} {h['name']}: sin persona asignada (puesto vacante; sus DW quedan sin responsable)")
            else:
                plan.warnings.append(f"{hid} {h['name']}: puesto sin persona asignada (no supervisa DW)")

    # ── skills y sus áreas (por categoría)
    cats = sorted({s.get("category") or "Sin categoría" for s in bundle["skill"]})
    plan.skill_areas.append({"slug": org_slug, "name": short, "path": f"{org_slug}/", "parent": None})
    for c in cats:
        plan.skill_areas.append(
            {"slug": slugify(c) or "otras", "name": c, "path": f"{org_slug}/{slugify(c) or 'otras'}/", "parent": f"{org_slug}/"}
        )
    publicar = bool(cfg.get("publicar_skills", True))
    for s in bundle["skill"]:
        body = s["content_md"]
        extra = [
            f"**{t}**\n{_section(body, t)}"
            for t in ("Cuándo usarla", "Entradas", "Salidas", "Nivel de riesgo")
            if _section(body, t)
        ]
        plan.skills.append(
            {
                "id": s["id"],
                "slug": slugify(s["id"]),
                "name": _clip(s["name"], 200),
                "version": _clip(s.get("version") or "v1", 16),
                "status": "publicado" if publicar else "borrador",
                "summary": _plain(_section(body, "Descripción")) or None,
                "description": "\n\n".join(extra) or None,
                "flujo": _numbered(_section(body, "Procedimiento")),
                "reglas": _bullets(_section(body, "Validaciones")),
                "required_tools": [slugify(m) for m in s.get("required_mcps") or []],
                "area_path": f"{org_slug}/{slugify(s.get('category') or 'Sin categoría') or 'otras'}/",
            }
        )

    # ── MCP
    endpoints = cfg.get("mcp_endpoints") or {}
    for m in bundle["mcp_server"]:
        ep = endpoints.get(m["id"]) or m.get("endpoint")
        host = port = path = None
        tls = True
        if ep:
            u = urlparse(ep if "://" in ep else f"http://{ep}")
            host, port, path, tls = u.hostname, u.port, u.path or None, u.scheme == "https"
        tools = []
        seen: set[str] = set()
        for t in m.get("tools") or []:
            for name in [x.strip() for x in str(t["tool"]).split("/") if x.strip()]:
                slug = re.sub(r"[^a-z0-9_.*-]+", "_", name.lower()).strip("_")[:80]
                if not slug or slug in seen:
                    continue
                seen.add(slug)
                desc = t.get("descripcion") or ""
                if t.get("requiere_token"):
                    desc = f"{desc} · Requiere token de aprobación humana".strip(" ·")
                gov = str(t.get("governance") or "").strip().lower()
                tools.append({"slug": slug, "name": _clip(name, 120), "description": desc,
                              "governance": gov if gov in _GOVERNANCE else ""})
        proposito = _plain(_section(m["content_md"], "Propósito")).split("\n")[0]
        plan.mcps.append(
            {
                "id": m["id"],
                "slug": slugify(m["id"]),
                "name": _clip(m["name"], 120),
                "domain": _clip(proposito, 200) or None,
                "host": host,
                "port": port,
                "path": path,
                "tls": tls,
                "status": "activo" if ep else "inactivo",
                "simulated": not bool(ep),
                "tools": tools,
            }
        )

    # ── conocimiento: todo el paquete, un área por carpeta
    kb_area: dict[str, str] = {}
    area_by_folder: dict[str, dict[str, Any]] = {}
    for did, (fm, body, p) in sorted(docs.items(), key=lambda kv: str(kv[1][2])):
        rel = paq.rel(p)
        folder = rel.split("/")[0] if "/" in rel else "00-organizacion"
        key, label = _FOLDER_AREAS.get(folder, (slugify(folder), folder))
        slug = f"{org_slug}-{key}"[:80]
        if folder not in area_by_folder:
            area_by_folder[folder] = {"slug": slug, "name": f"{short} · {label}", "prefix": f"{slug}/", "docs": []}
        area = area_by_folder[folder]
        fname = Path(rel).name if "/" in rel else f"00-{Path(rel).name}"
        path = f"{area['prefix']}{fname}"
        area["docs"].append({"id": did, "title": fm.get("nombre") or did, "file": fname})
        plan.files.append({"path": path, "content": p.read_text(encoding="utf-8")})
        kb_area[did] = slug
    for folder in sorted(area_by_folder):
        a = area_by_folder[folder]
        lines = [f"# {a['name']}", "", "Documentos cargados desde el paquete de organización.", ""]
        lines += [f"- [{d['title']}]({d['file']}) · `{d['id']}`" for d in a["docs"]]
        plan.files.append({"path": f"{a['prefix']}README.md", "content": "\n".join(lines) + "\n"})
        plan.knowledge_areas.append({"slug": a["slug"], "name": a["name"][:200], "prefix": a["prefix"]})
    org_area = area_by_folder.get("00-organizacion", {}).get("slug")

    # ── agentes
    skills_of: dict[str, list[str]] = {}
    for r in bundle["agent_skill"]:
        skills_of.setdefault(r["agent_id"], []).append(r["skill_id"])
    mcps_of: dict[str, list[dict[str, Any]]] = {}
    for r in bundle["agent_mcp"]:
        mcps_of.setdefault(r["agent_id"], []).append(r)
    triggers_of: dict[str, list[dict[str, Any]]] = {}
    for t in bundle["trigger"]:
        triggers_of.setdefault(t["agent_id"], []).append(
            {"id": t["id"], "cron": t["cron"], "timezone": t["timezone"], "tarea": t["task"], "activa": bool(t["enabled"])}
        )
    enabled = str(cfg.get("estado_agentes", "detenido")).lower() == "activo"
    # Concesión tool a tool solo para conectores cuyo paquete clasifica sus tools (columna «Gobierno»).
    tools_of_mcp = {m["id"]: {t["slug"] for t in m["tools"] if t.get("governance")} for m in plan.mcps}
    llm = ((cfg.get("modelos") or {}).get("llm")) or None
    for a in sorted(bundle["agent"], key=lambda x: x["id"]):
        fm, body, p = docs[a["id"]]
        sup = humans_by_id.get(a["supervisor_role_id"])
        reglas = [
            {"label": "Supervisor humano", "detail": f"{a['supervisor_role_id']} · {sup['name'] if sup else '—'}"},
            {"label": "Autonomía", "detail": f"{a['autonomy_level']} al cargar · máximo {a['autonomy_max']}"},
        ]
        if a["veto"]:
            reglas.append({"label": "Derecho de veto", "detail": "Puede bloquear cualquier pieza; solo un humano de nivel superior lo levanta con justificación registrada."})
        perm = []
        for r in mcps_of.get(a["id"], []):
            perm.append(f"{r['mcp_id']}: {', '.join(_plain(s) for s in r['scopes'])}")
        if perm:
            reglas.append({"label": "Permisos MCP", "detail": " · ".join(perm)})
        areas = {org_area} if org_area else set()
        areas |= {kb_area[k] for k in a.get("knowledge") or [] if k in kb_area}
        tc: dict[str, Any] = {"programadas": triggers_of.get(a["id"], [])}
        if a.get("model_profile"):
            tc["perfil_modelo"] = a["model_profile"]
        plan.agents.append(
            {
                "id": a["id"],
                "slug": slugify(Path(p).stem)[:80],
                "name": _clip(f"{a['id']} {a['name']}", 200),
                "area": a.get("area"),
                "mission": a["system_prompt"],
                # AgentOut.reglas es list[str]
                "reglas": [f"{r['label']}: {r['detail']}" for r in reglas],
                "enabled": enabled,
                "owner": sup["name"] if sup else None,
                "llm": llm,
                "skills": [slugify(s) for s in skills_of.get(a["id"], [])],
                "mcps": [_agent_mcp_grant(r, tools_of_mcp.get(r["mcp_id"], set()), plan.warnings, a["id"])
                         for r in mcps_of.get(a["id"], [])],
                "knowledge_areas": sorted(x for x in areas if x),
                "trigger_config": tc,
                "supervisor": a["supervisor_role_id"],
                "target_level": AUTONOMIA_A_NIVEL.get(a["autonomy_max"], 2),
                # Límites del motor por agente (checkpoint_config): rondas de tools y tokens de salida
                "checkpoint": {k: int(v) for k, v in (a.get("limits") or {}).items()
                               if k in _LIMITES and str(v).isdigit()},
            }
        )

    # ── canales del bus de mensajería (CWP 3.2)
    slug_of = {a["id"]: a["slug"] for a in plan.agents}
    for c in bundle.get("bus_channel") or []:
        subs = [slug_of[x] for x in c.get("subscribers") or [] if x in slug_of]
        faltan = [x for x in c.get("subscribers") or [] if x not in slug_of]
        if faltan:
            plan.warnings.append(f"canal {c['slug']}: suscriptores inexistentes {faltan}")
        plan.channels.append({"slug": slugify(c["slug"])[:80], "name": _clip(c.get("name") or c["slug"], 200),
                              "description": c.get("description"), "subscribers": subs,
                              "requires_approval": bool(c.get("requires_approval"))})

    # ── procesos (SOP)
    for did, (fm, body, _) in sorted(docs.items()):
        if fm.get("tipo") != "procedimiento":
            continue
        for proc in parse_sop(fm, body):
            lanes: list[dict[str, Any]] = []
            lane_key: dict[str, str] = {}

            def lane_for(actor: Optional[str]) -> Optional[str]:
                if not actor:
                    return None
                if actor in lane_key:
                    return lane_key[actor]
                if actor.startswith("DW-"):
                    ag = agents_by_id.get(actor)
                    lanes.append({"key": actor.lower(), "name": f"{actor} {ag['name']}" if ag else actor, "kind": "agente", "agent": actor})
                elif actor.startswith("HUM-"):
                    h = humans_by_id.get(actor)
                    lanes.append({"key": actor.lower(), "name": f"{actor} {h['name']}" if h else actor, "kind": "humano", "position": actor})
                else:
                    txt = actor[4:]
                    lanes.append(
                        {"key": (slugify(txt)[:36] or f"l{len(lanes)}"), "name": _clip(txt, 120),
                         "kind": "externo" if _EXTERNOS.search(txt) and not re.search(r"studio|editorial", txt, re.I) else "humano"}
                    )
                lane_key[actor] = lanes[-1]["key"]
                return lane_key[actor]

            steps = [{"key": "inicio", "name": "Inicio", "kind": "inicio", "lane": lane_for(proc["steps"][0]["lane"])}]
            for n, s in enumerate(proc["steps"], start=1):
                lk = lane_for(s["lane"])
                actor = s["lane"] or ""
                kind = _step_kind(s["name"], actor)
                if actor.startswith("DW-"):
                    dara, cur, tgt = "delegar", 0, AUTONOMIA_A_NIVEL.get(agents_by_id[actor]["autonomy_max"], 2) if actor in agents_by_id else 2
                else:
                    dara, cur, tgt = "mantener", 0, 0
                desc = []
                if s.get("detail") and s["detail"] != s["name"]:
                    desc.append(s["detail"])
                if s.get("output"):
                    desc.append(f"Salida: {s['output']}")
                others = [i for i in s["ids"] if i != actor]
                if others:
                    desc.append(f"Intervienen también: {', '.join(dict.fromkeys(others))}")
                steps.append(
                    {"key": f"p{n:02d}", "name": _clip(s["name"], 200), "kind": kind, "lane": lk, "dara": dara,
                     "current_level": cur, "target_level": tgt, "sla": _clip(s.get("sla") or "", 120) or None,
                     "description": "\n".join(desc) or None,
                     "skills": [slugify(x) for x in s.get("skills") or []],
                     "agent": actor if actor.startswith("DW-") else None}
                )
            steps.append({"key": "fin", "name": "Fin", "kind": "fin", "lane": steps[-1]["lane"]})
            meta = [f"Propietario: {proc['owner_dw']}" if proc["owner_dw"] else "", f"Aprobador: {proc['aprobador_texto']}" if proc["aprobador_texto"] else ""]
            plan.processes.append(
                {
                    "code": _clip(proc["code"], 40),
                    "name": _clip(proc["name"], 200),
                    "owner": proc["approver"],
                    "description": "\n\n".join([x for x in [" · ".join(m for m in meta if m), *proc["notes"]] if x]) or None,
                    "lanes": lanes,
                    "steps": steps,
                    "tracking": proc.get("tracking"),
                }
            )
    return plan


# ─────────────────────────── base de datos ───────────────────────────


def current_counts(db: Session) -> dict[str, int]:
    return {
        "unidades": db.query(OrgUnit).count(),
        "puestos": db.query(OrgPosition).count(),
        "personas": db.query(OrgPerson).count(),
        "procesos": db.query(OrgProcess).count(),
        "agentes": db.query(Agent).count(),
        "skills": db.query(Skill).count(),
        "áreas de skills": db.query(SkillArea).count(),
        "conectores MCP (sin contar utils)": db.query(McpServer).filter(~McpServer.slug.in_(MCP_CONSERVAR)).count(),
        "canales de mensajería": db.query(BusChannel).count(),
    }


def wipe(db: Session, plan: Plan) -> list[str]:
    """Vacía la organización actual: organigrama, procesos, agentes (con su historial),
    skills, conectores MCP (salvo los del compose) y las áreas de conocimiento del paquete.
    Devuelve los binarios de historial a purgar tras confirmar."""
    from app.services.agent_catalog_service import delete_agent_rows

    db.query(OrgProcessStep).delete(synchronize_session=False)
    db.query(OrgProcess).delete(synchronize_session=False)
    db.query(OrgPersonAgent).delete(synchronize_session=False)
    db.query(OrgPerson).delete(synchronize_session=False)
    db.query(OrgPosition).update({OrgPosition.reports_to_id: None}, synchronize_session=False)
    db.query(OrgPosition).delete(synchronize_session=False)
    db.query(OrgUnit).update({OrgUnit.parent_id: None}, synchronize_session=False)
    db.query(OrgUnit).delete(synchronize_session=False)

    # Canales del bus: sus suscriptores son agentes de la organización que se sustituye.
    # Los mensajes se conservan (historial auditable; el canal es solo un texto en ellos).
    db.query(BusChannel).delete(synchronize_session=False)

    blobs: list[str] = []
    for agent in db.query(Agent).all():
        blobs += delete_agent_rows(db, agent)

    from app.core.tenancy import require_tenant_id

    tid = require_tenant_id()
    db.execute(skill_knowledge.delete().where(skill_knowledge.c.tenant_id == tid))
    db.execute(agent_skills.delete().where(agent_skills.c.tenant_id == tid))
    db.query(Skill).delete(synchronize_session=False)
    db.query(SkillArea).update({SkillArea.parent_id: None}, synchronize_session=False)
    db.query(SkillArea).delete(synchronize_session=False)

    servers = db.query(McpServer).filter(~McpServer.slug.in_(MCP_CONSERVAR)).all()
    ids = [s.id for s in servers]
    if ids:
        tool_ids = [t.id for t in db.query(McpTool.id).filter(McpTool.server_id.in_(ids)).all()]
        if tool_ids:
            db.query(RoleMcpToolGrant).filter(RoleMcpToolGrant.mcp_tool_id.in_(tool_ids)).delete(synchronize_session=False)
        db.query(RoleMcpGrant).filter(RoleMcpGrant.mcp_server_id.in_(ids)).delete(synchronize_session=False)
        db.query(AgentMcpGrant).filter(AgentMcpGrant.mcp_server_id.in_(ids)).delete(synchronize_session=False)
        db.query(McpTool).filter(McpTool.server_id.in_(ids)).delete(synchronize_session=False)
        db.query(McpServer).filter(McpServer.id.in_(ids)).delete(synchronize_session=False)

    slugs = [a["slug"] for a in plan.knowledge_areas]
    if plan.purge_knowledge:
        # Sustitución completa: fuera todas las áreas de la organización anterior (salvo «general»).
        areas = db.query(KnowledgeArea).filter(~KnowledgeArea.slug.in_(AREAS_CONSERVAR)).all()
    else:
        areas = db.query(KnowledgeArea).filter(KnowledgeArea.slug.in_(slugs)).all()
    for area in areas:
        if area.slug not in slugs:
            plan.purged_prefixes.append(area.path_prefix)
        db.delete(area)
    db.flush()
    return blobs


def insert(db: Session, plan: Plan) -> dict[str, Any]:
    uid = lambda: str(uuid.uuid4())  # noqa: E731

    # conocimiento (áreas; los ficheros se escriben tras confirmar)
    area_ids: dict[str, str] = {}
    for a in plan.knowledge_areas:
        row = KnowledgeArea(id=uid(), slug=a["slug"], name=a["name"], path_prefix=a["prefix"],
                            description=f"Cargado desde el paquete {plan.org_id}.")
        db.add(row)
        area_ids[a["slug"]] = row.id

    # skills
    sa_ids: dict[str, str] = {}
    for a in plan.skill_areas:
        row = SkillArea(id=uid(), slug=a["slug"], name=a["name"], path=a["path"], parent_id=sa_ids.get(a["parent"] or ""))
        db.add(row)
        db.flush()
        sa_ids[a["path"]] = row.id
    skill_rows: dict[str, Skill] = {}
    for s in plan.skills:
        row = Skill(
            id=uid(), slug=s["slug"], name=s["name"], version=s["version"], status=s["status"], owner=plan.org_name,
            summary=s["summary"], description=s["description"], flujo=s["flujo"], reglas=s["reglas"], done_when={},
            required_tools=s["required_tools"], guardrails=[], history=[], area_id=sa_ids.get(s["area_path"]),
        )
        db.add(row)
        skill_rows[s["slug"]] = row

    # MCP
    mcp_rows: dict[str, McpServer] = {}
    tool_rows: dict[tuple[str, str], McpTool] = {}
    for m in plan.mcps:
        row = McpServer(id=uid(), slug=m["slug"], name=m["name"], domain=m["domain"], host=m["host"], port=m["port"],
                        path=m["path"], tls=m["tls"], status=m["status"], simulated=m["simulated"])
        db.add(row)
        for t in m["tools"]:
            tool = McpTool(id=uid(), server_id=row.id, slug=t["slug"], name=t["name"], description=t["description"],
                           governance=t.get("governance") or "")
            db.add(tool)
            tool_rows[(m["slug"], t["slug"])] = tool
        mcp_rows[m["slug"]] = row
    db.flush()

    # personas → usuarios CWP por email
    emails = [p["email"] for p in plan.people if p.get("email")]
    if plan.default_owner_email:
        emails.append(plan.default_owner_email)
    users = {u.email.lower(): u for u in db.query(User).filter(User.email.in_(emails)).all()} if emails else {}

    # agentes
    agent_rows: dict[str, Agent] = {}
    person_of_role: dict[str, list[dict[str, Any]]] = {}
    for p in plan.people:
        person_of_role.setdefault(p["position"], []).append(p)
    for a in plan.agents:
        owner_person = (person_of_role.get(a["supervisor"]) or [None])[0]
        owner_user = users.get((owner_person or {}).get("email") or "") or users.get(plan.default_owner_email or "")
        row = Agent(
            id=uid(), slug=a["slug"], name=a["name"], type="own", mode="reactive", status="prototipo",
            enabled=a["enabled"], mission=a["mission"], reglas=a["reglas"], owner=a["owner"],
            owner_user_id=owner_user.id if owner_user else None, alcance=[a["area"]] if a["area"] else [],
            response_config={}, trigger_config=a["trigger_config"], routing_users=[], llm_deployment=a["llm"],
            checkpoint_config=a.get("checkpoint") or None,
        )
        row.skills = [skill_rows[s] for s in a["skills"] if s in skill_rows]
        db.add(row)
        db.flush()
        for g in a["mcps"]:
            if g["slug"] in mcp_rows:
                db.add(AgentMcpGrant(agent_id=row.id, mcp_server_id=mcp_rows[g["slug"]].id, access_level=g["level"]))
                for t in g.get("tools") or []:
                    tool = tool_rows.get((g["slug"], t))
                    if tool is not None:
                        db.add(AgentMcpToolGrant(agent_id=row.id, mcp_tool_id=tool.id))
        for slug in a["knowledge_areas"]:
            if slug in area_ids:
                db.add(AgentKnowledgeGrant(agent_id=row.id, area_id=area_ids[slug], access_level="read"))
        agent_rows[a["id"]] = row

    # canales del bus
    for c in plan.channels:
        db.add(BusChannel(id=uid(), slug=c["slug"], name=c["name"], description=c.get("description"),
                          subscribers=c["subscribers"], requires_approval=c["requires_approval"], paused=False))

    # organigrama
    unit_ids: dict[str, str] = {}
    for i, u in enumerate(plan.units):
        row = OrgUnit(id=uid(), slug=u["slug"], name=u["name"], kind=u["kind"], parent_id=unit_ids.get(u["parent"] or ""),
                      description=u.get("description"), sort_order=u.get("sort_order", i))
        db.add(row)
        db.flush()
        unit_ids[u["key"]] = row.id
    pos_ids: dict[str, str] = {}
    for p in plan.positions:
        pos_ids[p["code"]] = uid()
    for p in plan.positions:
        resp = [
            {
                "id": uuid.uuid4().hex[:12], "text": r["text"], "dara": r["dara"], "current_level": r["current_level"],
                "target_level": r["target_level"], "agent_id": agent_rows[r["agent"]].id if r["agent"] in agent_rows else None,
                "dedicacion_pct": None,
            }
            for r in p["responsibilities"]
        ]
        db.add(OrgPosition(
            id=pos_ids[p["code"]], code=p["code"], title=_clip(p["title"], 200), unit_id=unit_ids.get(p["unit"]),
            reports_to_id=None, mission=p["mission"], description=p["description"], responsibilities=resp,
            competencies=p["competencies"], kpis=p["kpis"], systems=p["systems"], sort_order=p["sort_order"],
        ))
    db.flush()
    for p in plan.positions:
        if p["reports_to"] in pos_ids:
            db.get(OrgPosition, pos_ids[p["code"]]).reports_to_id = pos_ids[p["reports_to"]]
    for i, person in enumerate(plan.people):
        user = users.get(person.get("email") or "")
        full_name = person["name"]
        if user and (user.first_name or user.last_name):
            full_name = " ".join(x for x in [user.first_name, user.last_name] if x)
        row = OrgPerson(id=uid(), full_name=_clip(full_name, 200), email=person.get("email"), position_id=pos_ids.get(person["position"]),
                        user_id=user.id if user else None, sort_order=i)
        db.add(row)
        db.flush()
        for aid in person["agents"]:
            if aid in agent_rows:
                db.add(OrgPersonAgent(person_id=row.id, agent_id=agent_rows[aid].id, relation="responsable"))

    # procesos
    for i, pr in enumerate(plan.processes):
        owner_pos = pos_ids.get(pr["owner"] or "")
        owner_unit = next((p["unit"] for p in plan.positions if p["code"] == pr["owner"]), None)
        lanes = [
            {
                "key": l["key"], "name": l["name"], "kind": l["kind"],
                "position_id": pos_ids.get(l.get("position") or ""),
                "agent_id": agent_rows[l["agent"]].id if l.get("agent") in agent_rows else None,
            }
            for l in pr["lanes"]
        ]
        proc = OrgProcess(id=uid(), code=pr["code"], name=pr["name"], unit_id=unit_ids.get(owner_unit or ""),
                          owner_position_id=owner_pos, description=pr["description"], status="activo", lanes=lanes, sort_order=i,
                          tracking=pr.get("tracking"))
        proc.steps = [
            OrgProcessStep(
                id=uid(), position=j, key=s["key"], name=s["name"], kind=s["kind"], lane_key=s["lane"],
                description=s.get("description"), dara=s.get("dara") if s["kind"] not in ("inicio", "fin") else None,
                current_level=s.get("current_level", 0), target_level=s.get("target_level", 0),
                agent_id=agent_rows[s["agent"]].id if s.get("agent") in agent_rows else None,
                tools=[], skills=s.get("skills") or None, sla=s.get("sla"), duration_min=None, next=[],
            )
            for j, s in enumerate(pr["steps"])
        ]
        db.add(proc)
    # rol operador: las tools que usan los agentes del paquete y lectura del conocimiento
    if plan.grant_operador:
        role = db.query(Role).filter(Role.name == ROL_OPERADOR).first()
        if role is None:
            plan.warnings.append("No existe el rol «operador»: sin concesiones de rol")
        else:
            usadas: dict[str, set[str]] = {}
            for a in plan.agents:
                for g in a["mcps"]:
                    usadas.setdefault(g["slug"], set()).update(g.get("tools") or [])
            for slug, server in mcp_rows.items():
                db.add(RoleMcpGrant(role_id=role.id, mcp_server_id=server.id, access_level="custom"))
                for t in sorted(usadas.get(slug, set())):
                    if (slug, t) in tool_rows:
                        db.add(RoleMcpToolGrant(role_id=role.id, mcp_tool_id=tool_rows[(slug, t)].id))
            for area_id in area_ids.values():
                db.add(RoleKnowledgeGrant(role_id=role.id, area_id=area_id, access_level="read"))
    db.flush()
    return {"agents": agent_rows}


def verify(db: Session, plan: Plan) -> list[str]:
    fallos = []
    checks = {
        "unidades": db.query(OrgUnit).count(),
        "puestos": db.query(OrgPosition).count(),
        "personas": db.query(OrgPerson).count(),
        "agentes": db.query(Agent).count(),
        "skills": db.query(Skill).count(),
        "conectores MCP": db.query(McpServer).filter(~McpServer.slug.in_(MCP_CONSERVAR)).count(),
        "procesos": db.query(OrgProcess).count(),
        "canales de mensajería": db.query(BusChannel).count(),
    }
    expected = plan.counts()
    for k, v in checks.items():
        if v != expected[k]:
            fallos.append(f"{k}: esperado {expected[k]}, encontrado {v}")
    vacios = [a.slug for a in db.query(Agent).all() if not (a.mission or "").strip()]
    if vacios:
        fallos.append(f"agentes sin prompt: {vacios}")
    n_tool_grants = db.query(AgentMcpToolGrant).count()
    if n_tool_grants != expected["concesiones tool a tool"]:
        fallos.append(f"concesiones tool a tool: esperado {expected['concesiones tool a tool']}, encontrado {n_tool_grants}")
    return fallos


def purge_files(plan: Plan) -> int:
    """Borra del almacén los documentos de las áreas de conocimiento eliminadas."""
    from app.services.knowledge_storage import get_knowledge_storage

    storage = get_knowledge_storage()
    n = 0
    pending = list(plan.purged_prefixes)
    while pending:
        prefix = pending.pop()
        try:
            entries = storage.list(prefix)
        except Exception:  # noqa: BLE001
            continue
        for e in entries:
            if e.is_folder:
                pending.append(e.path if e.path.endswith("/") else f"{e.path}/")
                continue
            try:
                storage.delete(e.path)
                n += 1
            except Exception:  # noqa: BLE001
                pass
    return n


def discover_tools(db: Session, plan: Plan) -> list[str]:
    """Descubre en vivo las tools de los MCP con endpoint (esquemas de entrada).

    Conserva la clasificación del paquete (se casa por nombre); lo que el servidor exponga y el
    paquete no declare queda sin clasificar (fail-closed). Devuelve una línea por conector.
    """
    from app.services.mcp_catalog_service import discover_mcp_tools

    lines = []
    for m in plan.mcps:
        if not m.get("host"):
            continue
        server = db.query(McpServer).filter(McpServer.slug == m["slug"]).first()
        if server is None:
            continue
        res = discover_mcp_tools(db, server)
        if res.get("ok"):
            sin = [t.name for t in server.tools if not t.governance]
            lines.append(f"✔ {m['id']}: {len(server.tools)} tools con esquema" + (f" · sin clasificar: {sin}" if sin else ""))
        else:
            lines.append(f"⚠ {m['id']}: no responde ({res.get('error')}); se descubrirán al arrancar el servicio")
    return lines


def write_files(plan: Plan) -> int:
    from app.services.knowledge_storage import get_knowledge_storage

    storage = get_knowledge_storage()
    for f in plan.files:
        storage.save(f["path"], f["content"].encode("utf-8"))
    return len(plan.files)


# ─────────────────────────── carga programática (alta de empresas) ───────────────────────────


def load_kit(kit: Path, config: str | None = None, overrides: dict[str, Any] | None = None):
    """Parser del kit (cwp_load.py) + validación. Devuelve (paquete, bundle, cfg)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(f"cwp_load_{uuid.uuid4().hex[:6]}", kit / "cwp_load.py")
    if spec is None or spec.loader is None:
        raise ValueError(f"No encuentro {kit / 'cwp_load.py'}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cfg_path = Path(config) if config else (kit / "config.yaml" if (kit / "config.yaml").exists() else kit / "config.example.yaml")
    cfg = mod.cargar_config(str(cfg_path))
    if overrides:
        cfg.update(overrides)
    raiz = (kit / cfg.get("paquete", "paquete")).resolve()
    if not raiz.exists():
        raiz = (kit / "paquete").resolve()
    paq = mod.Paquete(raiz, cfg)
    bundle = paq.bundle()
    errores = mod.validar_bundle(bundle)
    if errores:
        raise ValueError("El paquete tiene errores de coherencia: " + "; ".join(errores[:5]))
    return paq, bundle, cfg


def available_kits() -> list[dict[str, str]]:
    """Plantillas de organización disponibles para el alta (CWP_PACKAGES_DIR)."""
    import os

    import yaml

    root = Path(os.getenv("CWP_PACKAGES_DIR", "/app/paquetes"))
    out = []
    if not root.exists():
        return out
    for kit in sorted(p for p in root.iterdir() if (p / "cwp_load.py").exists()):
        name = kit.name
        readme = kit / "paquete" / "README.md"
        if readme.exists():
            text = readme.read_text(encoding="utf-8")
            if text.startswith("---"):
                try:
                    fm = yaml.safe_load(text.split("---")[1]) or {}
                    name = re.split(r"\s+[—–-]\s+", str(fm.get("nombre") or kit.name))[-1]
                except Exception:  # noqa: BLE001
                    pass
        out.append({"code": kit.name, "name": name})
    return out


def apply_kit_to_current_tenant(db: Session, kit_code: str, *, owner_email: str | None = None) -> dict[str, Any]:
    """Carga una plantilla en la empresa actual (empresa recién creada, sin datos)."""
    import os

    root = Path(os.getenv("CWP_PACKAGES_DIR", "/app/paquetes"))
    kit = (root / kit_code).resolve()
    if root.resolve() not in kit.parents or not (kit / "cwp_load.py").exists():
        raise ValueError("Plantilla de organización no disponible")
    overrides: dict[str, Any] = {"estado_agentes": "activo"}
    if owner_email:
        overrides["responsable_por_defecto"] = owner_email
    paq, bundle, cfg = load_kit(kit, overrides=overrides)
    if owner_email:
        cfg["humanos"] = {h["id"]: (owner_email if not h.get("external") else None) for h in bundle["human_role"]}
        paq, bundle, cfg = load_kit(kit, overrides={**overrides, "humanos": cfg["humanos"]})
    plan = build_plan(paq, bundle, cfg)
    wipe(db, plan)
    insert(db, plan)
    fallos = verify(db, plan)
    if fallos:
        db.rollback()
        raise ValueError("Verificación fallida: " + "; ".join(fallos))
    from app.core.tenancy import require_tenant_id
    from app.models.tenant import Tenant

    t = db.get(Tenant, require_tenant_id())
    if t is not None:
        t.settings = {**(t.settings or {}), "org_name": t.name, "paquete": plan.org_id}
    db.commit()
    write_files(plan)
    discovered = discover_tools(db, plan)
    return {"paquete": plan.org_id, "counts": plan.counts(), "mcp": discovered, "avisos": plan.warnings}
