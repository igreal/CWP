"""De un .cwpkg abierto a un plan de empresa: departamentos (cada uno con su plan de
organización), conocimiento general, conectores MCP del catálogo común y marca."""
from __future__ import annotations

import base64
import mimetypes
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

from app.services.cwpkg import kit_parser as K
from app.services.cwpkg.archive import DepartmentSpec, OpenedPackage, PackageError
from app.services.org_package_loader import Plan, build_plan, slugify

_TEXT = {".md", ".txt", ".csv", ".json", ".yaml", ".yml"}
_SKILLS_DIR = "skills"


@dataclass
class DeptPlan:
    spec: DepartmentSpec
    plan: Plan
    org_name: str


@dataclass
class GeneralArea:
    slug: str
    name: str
    prefix: str
    description: Optional[str]
    files: list[dict[str, Any]] = field(default_factory=list)  # {"path", "content"}


@dataclass
class CompanyPlan:
    package: OpenedPackage
    logo_data_url: Optional[str]
    departments: list[DeptPlan] = field(default_factory=list)
    general_areas: list[GeneralArea] = field(default_factory=list)
    mcps: list[dict[str, Any]] = field(default_factory=list)  # unión por slug (formato Plan.mcps)
    warnings: list[str] = field(default_factory=list)

    @property
    def manifest(self):
        return self.package.manifest

    def counts(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "departamentos": len(self.departments),
            "conectores MCP": len(self.mcps),
            "áreas de conocimiento general": len(self.general_areas),
            "documentos generales": sum(len(a.files) for a in self.general_areas),
        }
        for d in self.departments:
            c = d.plan.counts()
            out[f"depto:{d.spec.slug}"] = {k: c[k] for k in ("agentes", "skills", "áreas de conocimiento",
                                                             "documentos", "procesos", "canales de mensajería")}
        return out


def _logo(pkg: OpenedPackage) -> Optional[str]:
    rel = pkg.manifest.logo
    if not rel:
        return None
    p = pkg.path(rel)
    mime = mimetypes.guess_type(p.name)[0] or ""
    if p.suffix.lower() == ".svg":
        mime = "image/svg+xml"
    from app.services.department_service import DepartmentError, validate_logo

    try:
        return validate_logo(f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}")
    except DepartmentError as exc:
        raise PackageError(f"Logo: {exc}") from exc


def _dept_namespace(dp: DeptPlan) -> dict[str, str]:
    """Las áreas de conocimiento del departamento viven bajo d/<depto>/ y su slug lleva el depto
    (no chocan con las de otros departamentos ni con las generales)."""
    plan, dept = dp.plan, dp.spec.slug
    org = plan.org_slug
    remap: dict[str, str] = {}
    prefixes: dict[str, str] = {}
    area_prefixes: dict[str, str] = {}
    for a in plan.knowledge_areas:
        key = a["slug"][len(org) + 1:] if a["slug"].startswith(org + "-") else a["slug"]
        new_slug = f"{dept}-{key}"[:80]
        new_prefix = f"d/{dept}/{key}/"
        remap[a["slug"]] = new_slug
        prefixes[a["prefix"]] = new_prefix
        area_prefixes[key] = new_prefix
        a["slug"], a["prefix"] = new_slug, new_prefix
    for f in plan.files:
        for old, new in prefixes.items():
            if f["path"].startswith(old):
                f["path"] = new + f["path"][len(old):]
                break
    for ag in plan.agents:
        ag["knowledge_areas"] = sorted(remap.get(s, s) for s in ag.get("knowledge_areas") or [])
    # Nombres de área con el departamento (no con el nombre de la organización del kit)
    short = plan.org_name
    for a in plan.knowledge_areas:
        label = a["name"].split(" · ", 1)[1] if a["name"].startswith(short + " · ") else a["name"]
        a["name"] = f"{dp.spec.name} · {label}"[:200]
    # Las skills cuelgan de la marca del departamento, no de la organización del kit
    root = slugify(dp.spec.name) or dept
    skill_paths: dict[str, str] = {}
    for a in plan.skill_areas:
        old_path = a["path"]
        if a["parent"] is None:
            a["slug"], a["name"], a["path"] = root, dp.spec.name, f"{root}/"
        else:
            a["path"] = f"{root}/{old_path.split('/', 1)[1]}"
            a["parent"] = f"{root}/"
        skill_paths[old_path] = a["path"]
    for s in plan.skills:
        s["area_path"] = skill_paths.get(s["area_path"], s["area_path"])
    # Un mismo documento puede venir dos veces (README del kit y el índice generado): gana el último
    seen: dict[str, dict] = {}
    for f in plan.files:
        seen[f["path"]] = f
    plan.files = list(seen.values())
    return area_prefixes


def _department_skills(pkg: OpenedPackage, spec: DepartmentSpec, paq: Any) -> dict[str, tuple[str, str]]:
    """Skills propias del departamento (<conocimiento>/skills/SK-*.md): sustituyen a la skill del kit
    con el mismo id, que debe existir (los agentes la siguen citando por id). Devuelve {id: (fichero del
    kit, texto)} y deja la versión propia en el kit abierto para que el plan la use."""
    if not spec.knowledge:
        return {}
    root = pkg.path(spec.knowledge)
    folder = root / _SKILLS_DIR if root is not None else None
    if folder is None or not folder.is_dir():
        return {}
    own: dict[str, tuple[str, str]] = {}
    for path in sorted(folder.glob("*.md")):
        checked = pkg.path(path.relative_to(pkg.root).as_posix())
        if checked is None:
            continue
        text = checked.read_text(encoding="utf-8")
        fm, body = K.frontmatter(text)
        sid = fm.get("id")
        base = paq.docs.get(sid) if sid else None
        if base is None or base[0].get("tipo") != "skill" or fm.get("tipo") != "skill":
            raise PackageError(f"Departamento {spec.slug}: la skill propia {path.name} no sustituye a ninguna skill del kit")
        paq.docs[sid] = (fm, body, base[2])
        own[sid] = (base[2].name, text)
    return own


def _overlay_department_skill_files(dp: DeptPlan, own: dict[str, tuple[str, str]]) -> None:
    by_name = {name: text for name, text in own.values()}
    for f in dp.plan.files:
        name = f["path"].rsplit("/", 1)[-1]
        if name in by_name:
            f["content"] = by_name[name]


def _overlay_department_knowledge(pkg: OpenedPackage, dp: DeptPlan, area_prefixes: dict[str, str]) -> None:
    if not dp.spec.knowledge:
        return
    root = pkg.path(dp.spec.knowledge)
    if root is None:
        return
    for area_dir in sorted(root.iterdir()):
        if not area_dir.is_dir() or area_dir.name == _SKILLS_DIR:
            continue
        key = area_dir.name
        prefix = area_prefixes.get(key)
        if prefix is None:
            raise PackageError(f"Departamento {dp.spec.slug}: el área «{key}» del conocimiento propio no existe en el kit")
        for path in sorted(area_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in _TEXT:
                continue
            checked = pkg.path(path.relative_to(pkg.root).as_posix())
            if checked is None:
                continue
            relative = path.relative_to(area_dir).as_posix()
            dp.plan.files.append(
                {"path": f"{prefix}{relative}", "content": checked.read_text(encoding="utf-8")}
            )
    seen: dict[str, dict[str, Any]] = {}
    for file in dp.plan.files:
        seen[file["path"]] = file
    dp.plan.files = list(seen.values())


def _general_areas(pkg: OpenedPackage) -> list[GeneralArea]:
    rel = pkg.manifest.general_knowledge
    if not rel:
        return []
    root = pkg.path(rel)
    if root is None or not root.is_dir():
        raise PackageError(f"No encuentro la carpeta de conocimiento general {rel}")
    department_roots = [
        path.resolve()
        for department in pkg.manifest.departments
        if department.knowledge
        if (path := pkg.path(department.knowledge)) is not None
    ]
    areas: dict[str, GeneralArea] = {}
    for p in sorted(root.rglob("*")):
        resolved = p.resolve()
        if any(path == resolved or path in resolved.parents for path in department_roots):
            continue
        if not p.is_file() or p.suffix.lower() not in _TEXT:
            continue
        relp = p.relative_to(root).as_posix()
        folder = relp.split("/", 1)[0] if "/" in relp else "empresa"
        slug = slugify(folder)[:80] or "empresa"
        if slug not in areas:
            areas[slug] = GeneralArea(slug=slug, name=folder.replace("-", " ").capitalize(), prefix=f"{slug}/",
                                      description="Conocimiento general de la empresa (todos los departamentos).")
        inner = relp.split("/", 1)[1] if "/" in relp else relp
        areas[slug].files.append({"path": f"{slug}/{inner}", "content": p.read_text(encoding="utf-8")})
    for a in areas.values():
        readme = next((f for f in a.files if f["path"] == f"{a.slug}/README.md"), None)
        if readme:
            m = re.search(r"^#\s+(.+)$", readme["content"], re.M)
            if m:
                a.name = m.group(1).strip()[:200]
        else:
            lines = [f"# {a.name}", "", "Conocimiento general de la empresa.", ""]
            lines += [f"- [{Path(f['path']).name}]({f['path'][len(a.prefix):]})" for f in a.files]
            a.files.append({"path": f"{a.prefix}README.md", "content": "\n".join(lines) + "\n"})
    return list(areas.values())


def build_company_plan(pkg: OpenedPackage, *, owner_email: Optional[str] = None,
                       humans: Optional[dict[str, dict[str, Optional[str]]]] = None,
                       agents_active: Optional[bool] = None) -> CompanyPlan:
    """humans: {depto: {HUM-xx: email|None}} para asignar personas a los puestos al instalar."""
    cp = CompanyPlan(package=pkg, logo_data_url=_logo(pkg))
    cp.warnings.extend(pkg.warnings)
    mcps: dict[str, dict[str, Any]] = {}
    for spec in pkg.manifest.departments:
        kit = pkg.path(spec.kit or f"departamentos/{spec.slug}")
        cfg_path = kit / "config.yaml"
        cfg = (yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}) if cfg_path.exists() else {}
        cfg.pop("base_datos", None)
        if owner_email:
            cfg["responsable_por_defecto"] = owner_email
        if agents_active is not None:
            cfg["estado_agentes"] = "activo" if agents_active else "detenido"
        if humans and humans.get(spec.slug):
            cfg["humanos"] = {**(cfg.get("humanos") or {}), **humans[spec.slug]}
        # Los paquetes de 5.0 no borran nada: la sustitución completa no aplica
        cfg["borrar_conocimiento_anterior"] = False
        try:
            paq = K.Paquete((kit / cfg.get("paquete", "paquete")).resolve(), cfg, kit)
            if pkg.root.resolve() not in paq.raiz.parents:
                raise PackageError(f"Departamento {spec.slug}: ruta del paquete fuera del .cwpkg")
            own_skills = _department_skills(pkg, spec, paq)
            bundle = paq.bundle()
        except PackageError:
            raise
        except StopIteration as exc:
            raise PackageError(f"Departamento {spec.slug}: falta el documento de organización (tipo paquete-organizacion)") from exc
        except Exception as exc:  # noqa: BLE001
            raise PackageError(f"Departamento {spec.slug}: el kit no se puede leer ({exc})") from exc
        errores = K.validar_bundle(bundle)
        if errores:
            raise PackageError(f"Departamento {spec.slug}: " + "; ".join(errores[:6]))
        plan = build_plan(paq, bundle, cfg)
        dp = DeptPlan(spec=spec, plan=plan, org_name=plan.org_name)
        area_prefixes = _dept_namespace(dp)
        _overlay_department_knowledge(pkg, dp, area_prefixes)
        _overlay_department_skill_files(dp, own_skills)
        cp.departments.append(dp)
        cp.warnings.extend(f"[{spec.slug}] {w}" for w in plan.warnings)
        for m in plan.mcps:
            prev = mcps.get(m["slug"])
            if prev is None or (not prev.get("host") and m.get("host")):
                mcps[m["slug"]] = m
            elif prev is not None:
                known = {t["slug"] for t in prev["tools"]}
                prev["tools"].extend(t for t in m["tools"] if t["slug"] not in known)
    cp.mcps = sorted(mcps.values(), key=lambda m: m["slug"])
    cp.general_areas = _general_areas(pkg)
    return cp
