"""Sandbox de filesystem para el MCP utils: rutas relativas, sin escape."""
from __future__ import annotations

import hashlib
import os
import re
import zipfile
from pathlib import Path

_CTRL = re.compile(r"[\x00-\x1F\x7F]")
_UNSAFE_NAME = re.compile(r'[<>:"|?*\\/]')

DEPOSITO = "deposito"
INBOX = "inbox"
WORK = "work"
ALLOWED_ROOTS = (DEPOSITO, INBOX, WORK)

MAX_ZIP_MEMBERS = 200
MAX_ZIP_UNCOMPRESSED = 80 * 1024 * 1024


def fs_root() -> Path:
    raw = os.getenv("UTILS_FS_ROOT") or str(Path(__file__).resolve().parents[1] / "data" / "utils-fs")
    root = Path(raw).resolve()
    root.mkdir(parents=True, exist_ok=True)
    for sub in ALLOWED_ROOTS:
        (root / sub).mkdir(parents=True, exist_ok=True)
    return root


def safe_filename(name: str) -> str:
    text = _CTRL.sub("", str(name or "")).replace("\\", "/").rsplit("/", 1)[-1]
    text = _UNSAFE_NAME.sub("_", text).strip().strip(".")
    return text[:200] or "fichero"


def resolve_safe(rel: str, *, allow_deposito: bool = True) -> Path:
    """Resuelve una ruta relativa al sandbox. Rechaza escape y, si aplica, deposito."""
    raw = str(rel or "").replace("\\", "/").strip().lstrip("/")
    if not raw:
        return fs_root()
    if raw.startswith("..") or "/../" in f"/{raw}/":
        raise ValueError("Ruta no permitida")
    root = fs_root()
    target = (root / raw).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError("Ruta fuera del sandbox") from exc
    top = target.relative_to(root).parts[0] if target != root else ""
    if top == DEPOSITO and not allow_deposito:
        raise ValueError("El depósito solo se escribe con fs_depositar")
    return target


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def list_dir(rel: str = "") -> list[dict]:
    path = resolve_safe(rel)
    if not path.exists():
        raise FileNotFoundError(f"No existe {rel or '.'}")
    if path.is_file():
        return [{
            "nombre": path.name,
            "ruta": str(path.relative_to(fs_root())).replace("\\", "/"),
            "tipo": "fichero",
            "size_bytes": path.stat().st_size,
        }]
    items = []
    for child in sorted(path.iterdir(), key=lambda p: p.name.lower()):
        rel_child = str(child.relative_to(fs_root())).replace("\\", "/")
        items.append({
            "nombre": child.name,
            "ruta": rel_child,
            "tipo": "carpeta" if child.is_dir() else "fichero",
            "size_bytes": child.stat().st_size if child.is_file() else None,
        })
    return items


def write_bytes(rel: str, content: bytes, *, allow_deposito: bool = False) -> Path:
    if not content:
        raise ValueError("El fichero está vacío")
    path = resolve_safe(rel, allow_deposito=allow_deposito)
    if path.exists() and path.is_dir():
        raise ValueError("La ruta es una carpeta")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def inspect_zip(path: Path) -> dict:
    if not zipfile.is_zipfile(path):
        return {"es_zip": False}
    names: list[str] = []
    total = 0
    with zipfile.ZipFile(path) as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_MEMBERS:
            raise ValueError(f"ZIP con demasiadas entradas ({len(infos)})")
        for info in infos:
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or name.startswith("../") or "/../" in f"/{name}/":
                raise ValueError(f"Entrada ZIP peligrosa: {info.filename}")
            total += info.file_size
            if total > MAX_ZIP_UNCOMPRESSED:
                raise ValueError("ZIP demasiado grande al descomprimir")
            if not name.endswith("/"):
                names.append(safe_filename(name.rsplit("/", 1)[-1]))
    return {"es_zip": True, "entradas": names, "entradas_n": len(names)}
