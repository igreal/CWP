"""Biblioteca de archivos de la empresa (Mis documentos → Explorador).

Expone el árbol de datos que los agentes generan en el volumen compartido
(``./datos`` del stack, montado en el backend como ``EMPRESA_FS_ROOT``) para que
las personas lo naveguen, descarguen y depositen ficheros desde la UI.

Seguridad:
- confinamiento a la raíz (resolución de rutas + comprobación de padres);
- ``EMPRESA_FS_INCLUDE``: lista de carpetas de primer nivel visibles (vacío =
  todas las no denegadas). Permite enseñar solo las carpetas de la empresa;
- denylist de secretos y estado interno: ``credenciales``, ``*.db``, tokens…;
- permisos de la página ``documentos`` (view para leer, edit para escribir).
"""
from __future__ import annotations

import mimetypes
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_page_edit, require_page_view

router = APIRouter()

FS_ROOT = os.getenv("EMPRESA_FS_ROOT", "/data/empresa")
_INCLUDE = {p.strip() for p in os.getenv("EMPRESA_FS_INCLUDE", "").split(",") if p.strip()}
_EXTRA_DENY = {p.strip() for p in os.getenv("EMPRESA_FS_DENY", "").split(",") if p.strip()}

# Carpetas que nunca se listan ni se pueden abrir (credenciales, control interno).
DENY_DIRS = {"credenciales", "credentials", ".git", "node_modules", "__pycache__", "google"}
# Ficheros que nunca se listan ni se pueden descargar (secretos / BBDD internas).
DENY_FILE_PATTERNS = (
    "*.db", "*.db-*", "*.sqlite", "*.sqlite3", ".env", ".env.*",
    "*token*", "*credential*", "*secret*", "*.key", "*.pem", "*.p12", "*.pfx",
)
MAX_UPLOAD = int(os.getenv("BIBLIOTECA_MAX_BYTES", str(200 * 1024 * 1024)))


class BibliotecaError(Exception):
    pass


def _root() -> Path:
    root = Path(FS_ROOT)
    if not root.is_dir():
        raise BibliotecaError("El almacén de la empresa no está disponible")
    return root.resolve()


def _denied(rel: Path) -> bool:
    """True si la ruta toca una carpeta o fichero de la denylist."""
    import fnmatch

    for part in rel.parts[:-1]:
        if part in DENY_DIRS or part in _EXTRA_DENY or part.startswith("."):
            return True
    name = rel.parts[-1] if rel.parts else ""
    if name in DENY_DIRS or name in _EXTRA_DENY or name.startswith("."):
        return True
    return any(fnmatch.fnmatch(name.lower(), pat) for pat in DENY_FILE_PATTERNS)


def _resolve(ruta: str, *, must_exist: bool = True) -> Path:
    rel = Path(str(ruta or "").replace("\\", "/").lstrip("/"))
    if ".." in rel.parts:
        raise BibliotecaError("Ruta no permitida")
    if rel.parts and _denied(rel):
        raise BibliotecaError("Ruta no permitida")
    target = (_root() / rel).resolve()
    root = _root()
    if target != root and root not in target.parents:
        raise BibliotecaError("Ruta fuera del almacén")
    if must_exist and not target.exists():
        raise BibliotecaError("No existe")
    return target


def _entry(p: Path, root: Path) -> dict:
    st = p.stat()
    rel = p.relative_to(root).as_posix()
    es_dir = p.is_dir()
    ext = "" if es_dir else p.suffix.lower().lstrip(".")
    return {
        "nombre": p.name,
        "ruta": rel,
        "tipo": "carpeta" if es_dir else "fichero",
        "ext": ext,
        "size_bytes": 0 if es_dir else st.st_size,
        "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
    }


def _visible(p: Path, root: Path, depth: int) -> bool:
    rel = p.relative_to(root)
    if _denied(rel):
        return False
    # Regla de primer nivel: si hay include-list, solo esas carpetas.
    if depth == 1 and _INCLUDE and p.name not in _INCLUDE:
        return False
    return True


@router.get("")
def listar(ruta: str = Query(""), user=Depends(require_page_view("documentos"))):
    try:
        root = _root()
        target = _resolve(ruta)
    except BibliotecaError as exc:
        raise HTTPException(404, str(exc)) from exc
    if not target.is_dir():
        raise HTTPException(400, "La ruta no es una carpeta")
    rel = target.relative_to(root)
    depth = len(rel.parts)
    entradas = []
    try:
        for p in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
            try:
                if _visible(p, root, depth + 1):
                    entradas.append(_entry(p, root))
            except OSError:
                continue
    except OSError as exc:
        raise HTTPException(500, f"No se pudo listar la carpeta: {exc}") from exc
    migas = [{"nombre": "Empresa", "ruta": ""}]
    for i, part in enumerate(rel.parts):
        migas.append({"nombre": part, "ruta": "/".join(rel.parts[: i + 1])})
    return {"ruta": rel.as_posix(), "migas": migas, "entradas": entradas}


@router.get("/descargar")
def descargar(ruta: str = Query(...), inline: bool = Query(False),
              user=Depends(require_page_view("documentos"))):
    try:
        target = _resolve(ruta)
    except BibliotecaError as exc:
        raise HTTPException(404, str(exc)) from exc
    if not target.is_file():
        raise HTTPException(400, "La ruta no es un fichero")
    media = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    disposition = "inline" if inline else "attachment"
    quoted = quote(target.name)
    headers = {"Content-Disposition": f'{disposition}; filename="{quoted}"; filename*=UTF-8\'\'{quoted}'}
    return FileResponse(target, media_type=media, headers=headers)


@router.post("/subir")
async def subir(ruta: str = Form(""), fichero: UploadFile = File(...),
                user=Depends(require_page_edit("documentos"))):
    try:
        carpeta = _resolve(ruta)
    except BibliotecaError as exc:
        raise HTTPException(404, str(exc)) from exc
    if not carpeta.is_dir():
        raise HTTPException(400, "La ruta destino no es una carpeta")
    content = await fichero.read()
    if len(content) > MAX_UPLOAD:
        raise HTTPException(413, f"El fichero supera {MAX_UPLOAD // 1024 // 1024} MB")
    nombre = "".join(c if c.isalnum() or c in "._- ()" else "_" for c in (fichero.filename or "fichero"))[:200]
    if _denied(Path(nombre)):
        raise HTTPException(400, "Nombre no permitido")
    destino = carpeta / nombre
    if destino.exists():
        stem, suf = destino.stem, destino.suffix
        i = 2
        while destino.exists():
            destino = carpeta / f"{stem}-{i}{suf}"
            i += 1
    try:
        destino.write_bytes(content)
    except OSError as exc:
        raise HTTPException(500, f"No se pudo guardar: {exc}") from exc
    return _entry(destino, _root())


class CarpetaIn(BaseModel):
    ruta: str = ""
    nombre: str


@router.post("/carpeta")
def crear_carpeta(data: CarpetaIn, user=Depends(require_page_edit("documentos"))):
    nombre = "".join(c if c.isalnum() or c in "._- ()" else "_" for c in data.nombre.strip())[:120]
    if not nombre or _denied(Path(nombre)):
        raise HTTPException(400, "Nombre de carpeta no permitido")
    try:
        carpeta = _resolve(data.ruta)
    except BibliotecaError as exc:
        raise HTTPException(404, str(exc)) from exc
    if not carpeta.is_dir():
        raise HTTPException(400, "La ruta no es una carpeta")
    destino = carpeta / nombre
    if destino.exists():
        raise HTTPException(409, "Ya existe una entrada con ese nombre")
    try:
        destino.mkdir()
    except OSError as exc:
        raise HTTPException(500, f"No se pudo crear: {exc}") from exc
    return _entry(destino, _root())


@router.delete("")
def borrar(ruta: str = Query(...), user=Depends(require_page_edit("documentos"))):
    try:
        root = _root()
        target = _resolve(ruta)
    except BibliotecaError as exc:
        raise HTTPException(404, str(exc)) from exc
    if target == root:
        raise HTTPException(400, "No se puede borrar la raíz")
    try:
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
    except OSError as exc:
        raise HTTPException(500, f"No se pudo borrar: {exc}") from exc
    return {"ok": True}
