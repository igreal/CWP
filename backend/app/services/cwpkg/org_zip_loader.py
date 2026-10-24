"""CWP 6.0 · importador directo de paquetes de organización en zip (``cwp-paquete/1``).

Un ``.cwpkg`` de organización trae ``paquete.json`` (datos estructurados) +
``paquete/*.md`` (fichas narrativas con frontmatter). Este módulo produce el
mismo ``bundle``/``docs`` que genera ``cwp_load.py`` en los kits del directorio
``paquetes/``, así la carga reutiliza ``build_plan``/``wipe``/``insert``/``verify``
sin necesidad del parser de cada kit.

Estructura esperada del zip:
    paquete.json
    manifest.yaml            (opcional, solo informativo)
    paquete/NN-carpeta/*.md  (fichas con frontmatter «id: DW-XX», «tipo: …»)
"""
from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Optional

import yaml
from sqlalchemy.orm import Session

from app.core.tenancy import tenant_scope
from app.services.org_package_loader import build_plan, insert, verify, wipe, slugify

_CLASE_A_GOBERNANZA = {
    "lectura": "read",
    "interna": "write",
    "escritura": "write",
    "externa": "external",
    "legacy": "legacy",
}


def _split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Frontmatter YAML ``--- … ---`` + cuerpo markdown ({} si no hay)."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, flags=re.S)
    if not m:
        return {}, text
    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        fm = {}
    return fm if isinstance(fm, dict) else {}, m.group(2)


class _DocPath:
    """Path virtual de un .md dentro del zip (para ``docs[…][2]``)."""

    def __init__(self, name: str, content: str):
        self.name_in_zip = name
        self._content = content
        # Path de solo lectura para .stem/.name/__fspath__
        self._p = PurePosixPath(name)

    @property
    def stem(self) -> str:
        return self._p.stem

    @property
    def name(self) -> str:
        return self._p.name

    def read_text(self, encoding: str = "utf-8") -> str:
        return self._content

    def __fspath__(self) -> str:
        return self.name_in_zip

    def __str__(self) -> str:
        return self.name_in_zip


def _niveles(v: Any) -> str:
    """Normaliza «techo_autonomia»: acepta N0-N3 o número CWP 0-5 → clave AUTONOMIA_A_NIVEL."""
    s = str(v or "").strip().upper()
    if s in ("N0", "N1", "N2", "N3"):
        return s
    try:
        n = int(float(s))
    except (TypeError, ValueError):
        return "N1"
    return {0: "N0", 1: "N0", 2: "N0", 3: "N1", 4: "N2", 5: "N3"}.get(n, "N1")


class ZipPaquete:
    """Shim del ``Paquete`` de cwp_load.py: docs por id + rel() + pjson."""

    def __init__(self, files: dict[str, bytes]):
        self.files = files
        raw = files.get("paquete.json")
        if raw is None:
            raise ValueError("El zip no trae paquete.json (no es un paquete de organización)")
        self.pjson: dict[str, Any] = json.loads(raw.decode("utf-8"))
        self.docs: dict[str, tuple[dict[str, Any], str, _DocPath]] = {}
        for name, data in files.items():
            if not name.lower().endswith(".md"):
                continue
            text = data.decode("utf-8")
            fm, body = _split_frontmatter(text)
            # doc-id: frontmatter «id»/«slug»; si no, el prefijo código del nombre
            # (DW-00-coordinador-upbc.md → DW-00 · KB-ORG-02-puestos-humanos.md → KB-ORG-02)
            stem = PurePosixPath(name).stem
            m = re.match(r"^([A-Z]{2,}(?:-[A-Z0-9]+)+)\b", stem)
            did = str(fm.get("id") or fm.get("slug") or (m.group(1) if m else stem))
            # parse_sop solo procesa docs con tipo=procedimiento; los SOP del
            # kit no lo declaran (llevan «proceso: SOP-XX» o carpeta NN-sop).
            if not fm.get("tipo") and (fm.get("proceso") or did.upper().startswith("SOP-") or "/sop/" in name):
                fm["tipo"] = "procedimiento"
            self.docs[did] = (fm, body, _DocPath(name, text))
        self._ensure_organigrama()

    def _ensure_organigrama(self) -> None:
        """build_plan saca unidades/miembros de un diagrama mermaid en KB-ORG-02.
        Si el doc no lo trae, lo sintetizamos desde paquete.json (unidades,
        puestos y agentes por unidad; cada miembro reporta al responsable de su unidad)."""
        entry = self.docs.get("KB-ORG-02")
        if not entry:
            return
        from app.services.org_package_loader import parse_organigrama

        if parse_organigrama(entry[1]).get("units"):
            return  # el doc ya trae un organigrama mermaid utilizable
        unidades = {u["id"]: u for u in self.pjson.get("unidades") or []}
        if not unidades:
            return
        lines = ["\n\n```mermaid", "graph TD"]
        miembros: dict[str, list[str]] = {uid: [] for uid in unidades}
        for h in self.pjson.get("puestos") or []:
            uid = h.get("unidad")
            if uid in miembros:
                miembros[uid].append(str(h["id"]).replace("-", ""))
        for a in self.pjson.get("agentes") or []:
            uid = a.get("unidad")
            if uid in miembros:
                miembros[uid].append(str(a["id"]).replace("-", ""))
        for uid, u in unidades.items():
            # parse_organigrama exige clave \w+ en el subgraph: «U-DIR» → «UDIR»
            lines.append(f'  subgraph {str(uid).replace("-", "")}["{u.get("nombre") or uid}"]')
            lines += [f"    {m}[\"{m}\"]" for m in miembros[uid]]
            lines.append("  end")
        for uid, u in unidades.items():
            jefe = str(u.get("responsable") or "").replace("-", "")
            for m in miembros[uid]:
                if jefe and m != jefe:
                    lines.append(f"  {jefe} --> {m}")
        lines.append("```")
        fm, body, p = entry
        # parse_organigrama lee el PRIMER bloque mermaid: el nuestro va delante.
        self.docs["KB-ORG-02"] = (fm, "\n".join(lines) + "\n" + body, p)

    def rel(self, p: _DocPath) -> str:
        """Ruta relativa a la raíz de contenido (``paquete/``) — para agrupar por carpeta."""
        n = p.name_in_zip
        return n[len("paquete/"):] if n.startswith("paquete/") else n

    # ── bundle tablas (contrato de build_plan) ──────────────────────────────
    def bundle(self, *, org_name: str | None = None) -> dict[str, Any]:
        e = self.pjson.get("empresa") or {}
        fm_of = {did: fm for did, (fm, _b, _p) in self.docs.items()}
        body_of = {did: b for did, (_f, b, _p) in self.docs.items()}

        agentes: list[dict[str, Any]] = []
        agent_skill: list[dict[str, Any]] = []
        agent_mcp: list[dict[str, Any]] = []
        for a in self.pjson.get("agentes") or []:
            aid = a["id"]
            fm = fm_of.get(aid) or {}
            scopes: dict[str, list[str]] = {}
            for t in fm.get("tools") or a.get("tools") or []:
                if ":" in str(t):
                    srv, _, tool = str(t).partition(":")
                    scopes.setdefault(srv, []).append(tool)
            for srv, tools in scopes.items():
                agent_mcp.append({"agent_id": aid, "mcp_id": srv, "scopes": tools})
            for sk in fm.get("skills") or a.get("skills") or []:
                agent_skill.append({"agent_id": aid, "skill_id": str(sk)})
            agentes.append({
                "id": aid,
                "name": a.get("name") or fm.get("nombre") or aid,
                "supervisor_role_id": a.get("responsable") or fm.get("supervisor") or "",
                "autonomy_level": _niveles(a.get("nivel_inicial") or fm.get("nivel_inicial")),
                "autonomy_max": _niveles(a.get("techo_autonomia") or fm.get("techo_autonomia")),
                "veto": bool(a.get("veto") or fm.get("veto")),
                "model_profile": a.get("model_profile") or fm.get("model_profile"),
                "area": a.get("unidad") or fm.get("unidad"),
                "system_prompt": a.get("system_prompt") or a.get("mission") or "",
                "knowledge": a.get("knowledge") or fm.get("knowledge") or [],
                "limits": fm.get("limites") or a.get("limites") or {},
            })

        humans: list[dict[str, Any]] = []
        for h in self.pjson.get("puestos") or []:
            humans.append({
                "id": h["id"],
                "name": h.get("nombre") or h["id"],
                "description": h.get("descripcion") or "",
                "assigned_user": h.get("assigned_user"),
                "external": str(h.get("tipo") or "").lower() == "externo",
            })

        skills: list[dict[str, Any]] = []
        for s in self.pjson.get("skills") or []:
            slug = s.get("slug") or s.get("id") or slugify(s.get("nombre") or "")
            did = next((d for d, (fm, _b, _p) in self.docs.items() if (fm.get("slug") or d) == slug), slug)
            fm, body = fm_of.get(did) or {}, body_of.get(did) or ""
            skills.append({
                "id": slug,
                "name": s.get("nombre") or fm.get("nombre") or slug,
                "version": s.get("version") or "v1",
                "category": s.get("categoria") or fm.get("categoria") or "PBC",
                "content_md": body or s.get("descripcion") or "",
                "required_mcps": s.get("required_tools") or fm.get("required_tools") or [],
            })

        gobierno = self.pjson.get("tools_gobierno") or {}
        mcps: list[dict[str, Any]] = []
        for m in (self.pjson.get("mcp") or {}).get("servidores") or []:
            mid = m.get("nombre") or m.get("id")
            tools = []
            for t in m.get("tools") or []:
                tname = t.get("nombre") or t.get("tool") or ""
                gov = (gobierno.get(f"{mid}:{tname}") or {}).get("clase") or t.get("clase") or ""
                tools.append({
                    "tool": tname,
                    "descripcion": t.get("descripcion") or "",
                    "requiere_token": bool(t.get("requiere_token")),
                    "governance": _CLASE_A_GOBERNANZA.get(str(gov).lower(), str(gov).lower()),
                })
            mcps.append({
                "id": mid,
                "name": m.get("descripcion") or mid,
                "endpoint": m.get("url") or m.get("endpoint"),
                "content_md": f"# {mid}\n\n## Propósito\n\n{m.get('descripcion') or ''}\n",
                "tools": tools,
            })

        triggers = [
            {"id": t.get("id") or slugify(t.get("nombre") or ""), "agent_id": t.get("agente"),
             "cron": t.get("cron") or "", "timezone": t.get("zona") or "Europe/Madrid",
             "task": t.get("nombre") or t.get("instruccion") or "", "enabled": bool(t.get("activa", True))}
            for t in self.pjson.get("tareas") or []
        ]
        channels = [
            {"slug": c.get("nombre"), "name": c.get("nombre"), "description": c.get("descripcion"),
             "subscribers": c.get("suscriptores") or [], "requires_approval": bool(c.get("aprobacion"))}
            for c in self.pjson.get("canales") or []
        ]

        return {
            "organization": [{
                "id": e.get("codigo") or f"ORG-{str(org_name or e.get('slug') or 'PAQUETE').upper()}",
                "name": org_name or e.get("nombre") or "Organización",
                "description": e.get("descripcion") or "",
            }],
            "agent": agentes,
            "human_role": humans,
            "skill": skills,
            "mcp_server": mcps,
            "agent_skill": agent_skill,
            "agent_mcp": agent_mcp,
            "trigger": triggers,
            "bus_channel": channels,
        }


def _cfg(pjson: dict[str, Any], owner_email: str | None) -> dict[str, Any]:
    emp = pjson.get("empresa") or {}
    llm = ((emp.get("modelo_ia") or {}).get("recomendado")) or None
    cfg: dict[str, Any] = {
        "estado_agentes": "activo",
        "publicar_skills": True,
        # Necesario para que la recarga de un paquete sea idempotente (wipe
        # también limpia áreas de conocimiento, que chocan por path_prefix).
        "borrar_conocimiento_anterior": True,
        "conceder_rol_operador": True,
        "responsable_por_defecto": owner_email,
    }
    if llm:
        cfg["modelos"] = {"llm": llm}
    return cfg


def load_org_zip(
    db: Session,
    zip_bytes: bytes,
    *,
    tenant_slug: str,
    tenant_name: str | None = None,
    owner_email: str | None = None,
    department_slug: str | None = None,
    department_name: str | None = None,
) -> dict[str, Any]:
    """Carga un paquete de organización zip en la empresa ``tenant_slug``.

    Crea la empresa si no existe y vuelca el paquete dentro de su scope.
    Si se indica ``department_slug``, todo el contenido se carga en ese
    departamento (creado si no existe); si no, en el departamento por defecto.
    Devuelve el resumen (plan + verificación).
    """
    from app.models.department import Department
    from app.models.tenant import Tenant
    from app.services.department_service import create_department
    from app.services.tenant_service import create_tenant

    zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    files = {n: zf.read(n) for n in zf.namelist() if not n.endswith("/")}
    paq = ZipPaquete(files)

    emp = paq.pjson.get("empresa") or {}
    slug = (tenant_slug or emp.get("slug") or "").strip().lower()
    name = tenant_name or emp.get("nombre") or slug
    if not slug:
        raise ValueError("Indica el slug de la empresa (paquete sin empresa.slug)")

    tenant = db.query(Tenant).filter(Tenant.slug == slug).first()
    if tenant is None:
        tenant = create_tenant(db, slug=slug, name=name, owner_email=owner_email,
                               owner_password_hash=owner_email and None)
        db.flush()

    dept: Department | None = None
    if department_slug:
        dept = (
            db.query(Department)
            .filter(Department.slug == department_slug)
            .first()
        )
        if dept is None:
            with tenant_scope(str(tenant.id)):
                dept = create_department(db, slug=department_slug,
                                         name=department_name or department_slug.upper())
                db.flush()

    # Nombre/organización de la empresa destino, no la del paquete.
    bundle = paq.bundle(org_name=name)
    bundle["organization"][0]["id"] = f"ORG-{slug.upper()}"
    cfg = _cfg(paq.pjson, owner_email)

    with tenant_scope(str(tenant.id), str(dept.id) if dept else None):
        plan = build_plan(paq, bundle, cfg)
        # «seguimiento.fuente» puede venir como «mcp:tool» (string); el API la
        # sirve como objeto {mcp, tool}.
        for proc in plan.processes:
            tr = proc.get("tracking")
            if isinstance(tr, dict) and isinstance(tr.get("fuente"), str):
                m, _, tool = tr["fuente"].partition(":")
                tr["fuente"] = {"mcp": m or None, "tool": tool or tr["fuente"]}
        wipe(db, plan)
        out = insert(db, plan)
        fallos = verify(db, plan)
        if fallos:
            db.rollback()
            raise ValueError("Verificación fallida: " + "; ".join(fallos))
        db.commit()
    return {"empresa": slug, "nombre": name, "departamento": dept.slug if dept else None,
            "resultado": out, "avisos": plan.warnings, "verificacion": "ok"}


def preview_org_zip(zip_bytes: bytes) -> dict[str, Any]:
    """Resumen legible de un paquete de organización sin tocar la base de datos."""
    zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    files = {n: zf.read(n) for n in zf.namelist() if not n.endswith("/")}
    paq = ZipPaquete(files)
    e = paq.pjson.get("empresa") or {}
    return {
        "empresa": {"slug": e.get("slug"), "nombre": e.get("nombre"), "departamento": e.get("departamento")},
        "agentes": len(paq.pjson.get("agentes") or []),
        "puestos": len(paq.pjson.get("puestos") or []),
        "skills": len(paq.pjson.get("skills") or []),
        "conectores": len((paq.pjson.get("mcp") or {}).get("servidores") or []),
        "canales": len(paq.pjson.get("canales") or []),
        "procesos": len(paq.pjson.get("procesos") or []),
        "tareas": len(paq.pjson.get("tareas") or []),
        "documentos": len(paq.docs),
    }
