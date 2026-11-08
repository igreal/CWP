"""Formato .cwpkg: un zip con ``manifest.yaml`` que describe una empresa virtual completa.

```
manifest.yaml                    formato, paquete (id, versión…), empresa, departamentos
SIGNATURE                        firma HMAC-SHA256 de Cognition Workers (opcional)
marca/logo.svg                   logo de la empresa (png, svg, jpeg o webp)
conocimiento/<área>/*.md         conocimiento GENERAL de la empresa (todos los departamentos)
departamentos/<slug>/            un kit por departamento, formato «paquete de organización»:
    config.yaml                  responsables, estado de agentes, endpoints MCP…
    triggers.yaml                tareas programadas (opcional)
    paquete/00-organizacion/…    organización, organigrama, roles, gobierno y orquestación
    paquete/01-agentes/DW-*.md   digital workers
    paquete/02-skills/SK-*.md    skills
    paquete/03-mcp/MCP-*.md      conectores MCP (catálogo común de la plataforma)
    paquete/04-…/                conocimiento, procedimientos (SOP), plantillas
```

Un paquete es solo datos: los ``.py`` que traiga (p. ej. ``cwp_load.py``) se ignoran.
"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Optional

import yaml

FORMAT = "cwpkg/1"
MAX_FILES = 5000
MAX_UNCOMPRESSED = 300 * 1024 * 1024
MAX_FILE = 25 * 1024 * 1024
ALLOWED_EXT = {".md", ".yaml", ".yml", ".json", ".txt", ".csv", ".svg", ".png", ".jpg", ".jpeg", ".webp"}
IGNORED_EXT = {".py", ".pyc"}
SIGNATURE_FILE = "SIGNATURE"
SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
PKG_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,78}[a-z0-9]$")
VERSION_RE = re.compile(r"^\d+(\.\d+){0,3}([-+][0-9A-Za-z.-]+)?$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class PackageError(ValueError):
    """Paquete .cwpkg no válido."""


@dataclass
class DepartmentSpec:
    slug: str
    name: str
    color: Optional[str] = None
    label: Optional[str] = None
    description: Optional[str] = None
    kit: Optional[str] = None  # carpeta del kit dentro del paquete
    knowledge: Optional[str] = None


@dataclass
class Manifest:
    package_id: str
    name: str
    version: str
    kind: str = "company"  # company · addon
    vendor: Optional[str] = None
    description: Optional[str] = None
    company_slug: Optional[str] = None
    company_name: Optional[str] = None
    logo: Optional[str] = None
    brand_color: Optional[str] = None
    departments: list[DepartmentSpec] = field(default_factory=list)
    general_knowledge: Optional[str] = None
    mcp_dir: Optional[str] = None
    price_cents: Optional[int] = None
    raw: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.package_id, "nombre": self.name, "version": self.version, "tipo": self.kind,
            "proveedor": self.vendor, "descripcion": self.description,
            "empresa": {"slug": self.company_slug, "nombre": self.company_name, "logo": self.logo,
                        "color": self.brand_color},
            "departamentos": [d.__dict__ for d in self.departments],
            "conocimiento_general": self.general_knowledge, "mcp": self.mcp_dir,
        }


@dataclass
class OpenedPackage:
    root: Path
    manifest: Manifest
    sha256: str
    digest: str
    signed: bool
    signature_valid: Optional[bool]
    warnings: list[str] = field(default_factory=list)
    size_bytes: int = 0

    def path(self, rel: Optional[str]) -> Optional[Path]:
        if not rel:
            return None
        p = (self.root / rel).resolve()
        if self.root.resolve() not in p.parents and p != self.root.resolve():
            raise PackageError(f"Ruta fuera del paquete: {rel}")
        return p

    def cleanup(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


# ─────────────────────────── firma ───────────────────────────


def content_digest(files: dict[str, bytes]) -> str:
    """Huella canónica del contenido (todas las rutas salvo SIGNATURE, ordenadas)."""
    h = hashlib.sha256()
    for name in sorted(files):
        if name == SIGNATURE_FILE:
            continue
        h.update(name.encode("utf-8") + b"\0" + hashlib.sha256(files[name]).hexdigest().encode() + b"\n")
    return h.hexdigest()


def sign_digest(digest: str, key: str) -> str:
    return hmac.new(key.encode("utf-8"), digest.encode("ascii"), hashlib.sha256).hexdigest()


def _signature_state(files: dict[str, bytes], key: str) -> tuple[bool, Optional[bool], str]:
    digest = content_digest(files)
    raw = files.get(SIGNATURE_FILE)
    if raw is None:
        return False, None, digest
    try:
        sig = json.loads(raw.decode("utf-8"))
    except Exception:  # noqa: BLE001
        return True, False, digest
    if sig.get("digest") != digest:
        return True, False, digest
    if not key:
        return True, None, digest  # firmado, pero esta instalación no tiene la clave para comprobarlo
    return True, hmac.compare_digest(str(sig.get("sig") or ""), sign_digest(digest, key)), digest


# ─────────────────────────── manifiesto ───────────────────────────


def _s(v: Any) -> Optional[str]:
    if v is None:
        return None
    v = str(v).strip()
    return v or None


def parse_manifest(data: Any) -> Manifest:
    if not isinstance(data, dict):
        raise PackageError("manifest.yaml no es un objeto")
    fmt = _s(data.get("formato") or data.get("format"))
    if fmt != FORMAT:
        raise PackageError(f"Formato no soportado: {fmt!r} (se espera {FORMAT})")
    pkg = data.get("paquete") or data.get("package") or {}
    if not isinstance(pkg, dict):
        raise PackageError("Falta la sección «paquete»")
    pid = (_s(pkg.get("id")) or "").lower()
    if not PKG_ID_RE.match(pid):
        raise PackageError("paquete.id no válido (p. ej. cw.gestoria)")
    version = _s(pkg.get("version")) or ""
    if not VERSION_RE.match(version):
        raise PackageError("paquete.version no válida (p. ej. 1.0.0)")
    kind = (_s(pkg.get("tipo") or pkg.get("kind")) or "empresa").lower()
    kind = {"empresa": "company", "company": "company", "complemento": "addon", "addon": "addon"}.get(kind)
    if kind is None:
        raise PackageError("paquete.tipo debe ser «empresa» o «complemento»")
    emp = data.get("empresa") or data.get("company") or {}
    if not isinstance(emp, dict):
        raise PackageError("«empresa» no es un objeto")
    company_slug = (_s(emp.get("slug")) or "").lower() or None
    if company_slug and (not SLUG_RE.match(company_slug) or len(company_slug) < 3):
        raise PackageError("empresa.slug no válido")
    color = _s(emp.get("color"))
    if color and not COLOR_RE.match(color):
        raise PackageError("empresa.color debe ser #RRGGBB")
    depts: list[DepartmentSpec] = []
    seen: set[str] = set()
    for i, d in enumerate(data.get("departamentos") or data.get("departments") or []):
        if not isinstance(d, dict):
            raise PackageError(f"departamentos[{i}] no es un objeto")
        slug = (_s(d.get("slug")) or "").lower()
        if not SLUG_RE.match(slug):
            raise PackageError(f"departamentos[{i}].slug no válido")
        if slug in seen:
            raise PackageError(f"Departamento repetido: {slug}")
        seen.add(slug)
        dcolor = _s(d.get("color"))
        if dcolor and not COLOR_RE.match(dcolor):
            raise PackageError(f"departamentos[{i}].color debe ser #RRGGBB")
        depts.append(DepartmentSpec(
            slug=slug, name=_s(d.get("nombre") or d.get("name")) or slug, color=dcolor,
            label=(_s(d.get("rotulo") or d.get("label")) or "")[:40] or None,
            description=_s(d.get("descripcion") or d.get("description")),
            kit=_s(d.get("kit")),
            knowledge=_s(d.get("conocimiento") or d.get("knowledge")),
        ))
    if kind == "company" and not depts:
        raise PackageError("Un paquete de empresa necesita al menos un departamento")
    price = pkg.get("precio_cents")
    return Manifest(
        package_id=pid, name=_s(pkg.get("nombre") or pkg.get("name")) or pid, version=version, kind=kind,
        vendor=_s(pkg.get("proveedor") or pkg.get("vendor")), description=_s(pkg.get("descripcion")),
        company_slug=company_slug, company_name=_s(emp.get("nombre") or emp.get("name")),
        logo=_s(emp.get("logo")), brand_color=color.upper() if color else None, departments=depts,
        general_knowledge=_s(data.get("conocimiento_general") or data.get("general_knowledge")),
        mcp_dir=_s(data.get("mcp")),
        price_cents=int(price) if isinstance(price, (int, float)) else None,
        raw=data,
    )


# ─────────────────────────── apertura segura ───────────────────────────


def _safe_name(name: str) -> Optional[str]:
    if name.endswith("/"):
        return None
    p = PurePosixPath(name.replace("\\", "/"))
    if p.is_absolute() or any(part in ("..", "") for part in p.parts) or name.startswith("/"):
        raise PackageError(f"Ruta no permitida en el paquete: {name}")
    if p.parts and p.parts[0] in ("__MACOSX",) or p.name in (".DS_Store",):
        return None
    return str(p)


def read_zip(data: bytes) -> tuple[dict[str, bytes], list[str]]:
    """Lee el zip en memoria validando rutas, tamaños y tipos. Devuelve (ficheros, avisos)."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise PackageError("El fichero no es un .cwpkg (zip) válido") from exc
    infos = zf.infolist()
    if len(infos) > MAX_FILES:
        raise PackageError(f"Demasiados ficheros en el paquete (máx. {MAX_FILES})")
    total = 0
    files: dict[str, bytes] = {}
    warnings: list[str] = []
    for info in infos:
        name = _safe_name(info.filename)
        if name is None:
            continue
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise PackageError(f"Enlaces simbólicos no permitidos: {name}")
        ext = PurePosixPath(name).suffix.lower()
        if ext in IGNORED_EXT:
            warnings.append(f"Ignorado (un paquete no ejecuta código): {name}")
            continue
        if name != SIGNATURE_FILE and ext not in ALLOWED_EXT:
            raise PackageError(f"Tipo de fichero no permitido: {name}")
        if info.file_size > MAX_FILE:
            raise PackageError(f"Fichero demasiado grande: {name}")
        total += info.file_size
        if total > MAX_UNCOMPRESSED:
            raise PackageError("El paquete descomprimido es demasiado grande")
        with zf.open(info) as fh:
            content = fh.read(MAX_FILE + 1)
        if len(content) > MAX_FILE:
            raise PackageError(f"Fichero demasiado grande: {name}")
        files[name] = content
    # Un zip creado comprimiendo la carpeta: todo bajo un único directorio raíz
    if "manifest.yaml" not in files:
        tops = {n.split("/", 1)[0] for n in files if "/" in n}
        if len(tops) == 1 and all("/" in n for n in files):
            top = tops.pop()
            if f"{top}/manifest.yaml" in files:
                files = {n.split("/", 1)[1]: v for n, v in files.items()}
    if "manifest.yaml" not in files:
        raise PackageError("Falta manifest.yaml en la raíz del paquete")
    return files, warnings


def open_package(data: bytes, *, signing_key: str = "", require_signature: bool = False,
                 max_bytes: Optional[int] = None) -> OpenedPackage:
    if max_bytes and len(data) > max_bytes:
        raise PackageError(f"El paquete supera el tamaño máximo ({max_bytes // (1024 * 1024)} MB)")
    files, warnings = read_zip(data)
    try:
        manifest = parse_manifest(yaml.safe_load(files["manifest.yaml"].decode("utf-8")))
    except yaml.YAMLError as exc:
        raise PackageError(f"manifest.yaml no es YAML válido: {exc}") from exc
    signed, valid, digest = _signature_state(files, signing_key)
    if signed and valid is False:
        raise PackageError("La firma del paquete no es válida: el contenido se ha modificado o no es de Cognition Workers")
    if require_signature and not (signed and valid):
        raise PackageError("Esta instalación solo acepta paquetes firmados por Cognition Workers")
    if not signed:
        warnings.append("Paquete sin firma de Cognition Workers")
    elif valid is None:
        warnings.append("Paquete firmado, pero esta instalación no tiene la clave para verificarlo")
    root = Path(tempfile.mkdtemp(prefix="cwpkg-"))
    for name, content in files.items():
        dest = (root / name).resolve()
        if root.resolve() not in dest.parents:
            raise PackageError(f"Ruta fuera del paquete: {name}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
    pkg = OpenedPackage(root=root, manifest=manifest, sha256=hashlib.sha256(data).hexdigest(), digest=digest,
                        signed=signed, signature_valid=valid, warnings=warnings, size_bytes=len(data))
    for d in manifest.departments:
        try:
            kit = pkg.path(d.kit or f"departamentos/{d.slug}")
            knowledge = pkg.path(d.knowledge)
        except PackageError:
            pkg.cleanup()
            raise
        if kit is None or not (kit / "paquete").is_dir():
            pkg.cleanup()
            raise PackageError(f"Departamento {d.slug}: falta la carpeta del kit ({d.kit or 'departamentos/' + d.slug}/paquete)")
        if d.knowledge and (knowledge is None or not knowledge.is_dir()):
            pkg.cleanup()
            raise PackageError(f"Departamento {d.slug}: no encuentro la carpeta de conocimiento propio {d.knowledge}")
    if manifest.logo and not (root / manifest.logo).is_file():
        pkg.cleanup()
        raise PackageError(f"No encuentro el logo {manifest.logo}")
    return pkg


# ─────────────────────────── construcción ───────────────────────────


def build_package(src: Path, *, signing_key: str = "") -> bytes:
    """Empaqueta una carpeta en .cwpkg (y la firma si hay clave)."""
    src = Path(src)
    if not (src / "manifest.yaml").is_file():
        raise PackageError(f"{src} no tiene manifest.yaml")
    parse_manifest(yaml.safe_load((src / "manifest.yaml").read_text(encoding="utf-8")))
    files: dict[str, bytes] = {}
    for p in sorted(src.rglob("*")):
        if not p.is_file() or p.name in (".DS_Store", SIGNATURE_FILE) or "__pycache__" in p.parts:
            continue
        ext = p.suffix.lower()
        if ext in IGNORED_EXT:
            continue
        if ext not in ALLOWED_EXT:
            raise PackageError(f"Tipo de fichero no permitido: {p.relative_to(src)}")
        files[p.relative_to(src).as_posix()] = p.read_bytes()
    if signing_key:
        digest = content_digest(files)
        files[SIGNATURE_FILE] = json.dumps(
            {"alg": "HMAC-SHA256", "digest": digest, "sig": sign_digest(digest, signing_key),
             "emisor": "Cognition Workers"}, indent=2).encode("utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(files):
            zf.writestr(name, files[name])
    return buf.getvalue()
