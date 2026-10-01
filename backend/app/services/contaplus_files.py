"""Ficheros de ContaPlus por empresa: subida de DBF, lotes de enlace y su descarga.

Mismo árbol que lee el MCP ContaPlus (volumen compartido ``CONTAPLUS_DATA_ROOT``):

    <root>/tenants/<slug>/empresas/<codigo>/SUBCTA.DBF, DIARIO.DBF …
    <root>/tenants/<slug>/empresas.json            (nombre y comunidad de cada código)
    <root>/tenants/<slug>/enlace/<codigo>/{pendientes,importados}/<lote>/

La empresa heredada (instalación de una sola empresa) usa la raíz directamente.
"""
from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any, Optional

from app.core.config import settings
from app.core.tenancy import require_tenant_id

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,20}$")
LOTE_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
ALLOWED_EXT = {".dbf", ".cdx", ".fpt", ".ntx", ".mdx"}
MAX_UPLOAD_BYTES = 200 * 1024 * 1024


class ContaPlusFilesError(ValueError):
    pass


def tenant_root(db) -> Path:
    from app.models.tenant import Tenant

    root = Path(settings.CONTAPLUS_DATA_ROOT)
    t = db.get(Tenant, require_tenant_id())
    if t is None:
        raise ContaPlusFilesError("Empresa no encontrada")
    if (t.settings or {}).get("storage_prefix", None) == "":
        return root
    return root / "tenants" / t.slug


def _code(code: str) -> str:
    code = (code or "").strip()
    if not CODE_RE.match(code):
        raise ContaPlusFilesError("Código de empresa ContaPlus no válido (letras, números, - y _; máx. 20).")
    return code


def _meta_path(root: Path) -> Path:
    return root / "empresas.json"


def _load_meta(root: Path) -> dict[str, dict[str, Any]]:
    p = _meta_path(root)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _save_meta(root: Path, meta: dict[str, dict[str, Any]]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    _meta_path(root).write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def list_companies(db) -> list[dict[str, Any]]:
    root = tenant_root(db)
    meta = _load_meta(root)
    base = root / "empresas"
    out = []
    codes = set(meta)
    if base.exists():
        codes |= {p.name for p in base.iterdir() if p.is_dir()}
    for code in sorted(codes):
        folder = base / code
        files = sorted(p.name for p in folder.iterdir() if p.is_file()) if folder.exists() else []
        m = meta.get(code, {})
        out.append({
            "codigo": code,
            "nombre": m.get("nombre") or code,
            "comunidad": m.get("comunidad"),
            "ficheros": files,
            "lista": any(f.upper() == "SUBCTA.DBF" for f in files),
        })
    return out


def _safe_name(name: str) -> str:
    name = Path(name or "").name
    if not name or Path(name).suffix.lower() not in ALLOWED_EXT or not re.match(r"^[A-Za-z0-9_.-]{1,64}$", name):
        raise ContaPlusFilesError(f"Fichero no admitido: «{name}». Sube los .DBF (y .CDX/.FPT) de la empresa o un .zip.")
    return name.upper()


def save_company_files(db, code: str, files: list[tuple[str, bytes]], nombre: str = "", comunidad: str = "") -> dict:
    """Guarda los DBF de una empresa. Acepta ficheros sueltos o un .zip con ellos."""
    code = _code(code)
    root = tenant_root(db)
    target = root / "empresas" / code
    expanded: list[tuple[str, bytes]] = []
    total = 0
    for name, data in files:
        total += len(data)
        if total > MAX_UPLOAD_BYTES:
            raise ContaPlusFilesError("La subida supera 200 MB.")
        if (name or "").lower().endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as zf:
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        if Path(info.filename).suffix.lower() not in ALLOWED_EXT:
                            continue
                        total += info.file_size
                        if total > MAX_UPLOAD_BYTES:
                            raise ContaPlusFilesError("El contenido del .zip supera 200 MB.")
                        expanded.append((info.filename, zf.read(info)))
            except zipfile.BadZipFile as exc:
                raise ContaPlusFilesError("El .zip está dañado.") from exc
        else:
            expanded.append((name, data))
    if not expanded:
        raise ContaPlusFilesError("No hay ficheros DBF en la subida.")
    names = [(_safe_name(n), d) for n, d in expanded]
    if not any(n == "SUBCTA.DBF" for n, _ in names) and not (target / "SUBCTA.DBF").exists():
        raise ContaPlusFilesError("Falta SUBCTA.DBF (plan de subcuentas) de la empresa.")
    target.mkdir(parents=True, exist_ok=True)
    for n, d in names:
        (target / n).write_bytes(d)
    meta = _load_meta(root)
    entry = meta.get(code, {})
    if nombre:
        entry["nombre"] = nombre.strip()[:120]
    if comunidad:
        entry["comunidad"] = comunidad.strip()[:40]
    entry.pop("ruta", None)
    meta[code] = entry
    _save_meta(root, meta)
    return {"codigo": code, "ficheros": sorted(n for n, _ in names)}


def update_company(db, code: str, nombre: Optional[str], comunidad: Optional[str]) -> dict:
    code = _code(code)
    root = tenant_root(db)
    meta = _load_meta(root)
    entry = meta.get(code, {})
    if nombre is not None:
        entry["nombre"] = nombre.strip()[:120]
    if comunidad is not None:
        entry["comunidad"] = comunidad.strip()[:40] or None
    meta[code] = entry
    _save_meta(root, meta)
    return {"codigo": code, **entry}


def delete_company(db, code: str) -> None:
    code = _code(code)
    root = tenant_root(db)
    folder = root / "empresas" / code
    if folder.exists():
        shutil.rmtree(folder)
    meta = _load_meta(root)
    if meta.pop(code, None) is not None:
        _save_meta(root, meta)


def list_batches(db) -> list[dict[str, Any]]:
    root = tenant_root(db) / "enlace"
    out = []
    if not root.exists():
        return out
    for code_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        for estado in ("pendientes", "importados"):
            for meta in sorted((code_dir / estado).glob("*/lote.json")):
                try:
                    m = json.loads(meta.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    m = {}
                out.append({
                    "empresa": code_dir.name,
                    "estado": estado,
                    "lote": meta.parent.name,
                    **{k: m.get(k) for k in ("creado", "origen", "primer_asiento", "ultimo_asiento", "asientos", "total")},
                })
    return out


def _batch_dir(db, code: str, lote: str, estado: str = "pendientes") -> Path:
    code = _code(code)
    if not LOTE_RE.match(lote or ""):
        raise ContaPlusFilesError("Lote no válido")
    if estado not in ("pendientes", "importados"):
        raise ContaPlusFilesError("Estado no válido")
    d = tenant_root(db) / "enlace" / code / estado / lote
    if not d.is_dir():
        raise FileNotFoundError(lote)
    return d


def batch_zip(db, code: str, lote: str, estado: str = "pendientes") -> bytes:
    d = _batch_dir(db, code, lote, estado)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(d.iterdir()):
            if p.is_file():
                zf.write(p, arcname=p.name)
    return buf.getvalue()


def mark_imported(db, code: str, lote: str) -> dict:
    d = _batch_dir(db, code, lote, "pendientes")
    dest = d.parent.parent / "importados" / d.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    meta_p = d / "lote.json"
    if meta_p.exists():
        try:
            m = json.loads(meta_p.read_text(encoding="utf-8"))
            m["estado"] = "importado"
            meta_p.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        except json.JSONDecodeError:
            pass
    shutil.move(str(d), str(dest))
    return {"empresa": code, "lote": lote, "estado": "importados"}
