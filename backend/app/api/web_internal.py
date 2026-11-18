"""API interna del sitio web de la empresa (CWP 8.0) — solo agentes.

El sitio se sirve estático desde ``CWP_WEB_DIR`` (volumen compartido con nginx).
El agente de comunicación publica/edita ficheros: index.html, páginas, assets.
Límite por fichero: 512 KB; extensiones seguras whitelist.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

internal = APIRouter()

_INTERNAL_TOKEN = os.getenv("CWP_INTERNAL_TOKEN", "")
_WEB_DIR = Path(os.getenv("CWP_WEB_DIR", "/data/website"))
_ALLOWED = {".html", ".htm", ".css", ".js", ".txt", ".md", ".svg",
            ".png", ".jpg", ".jpeg", ".webp", ".ico", ".json", ".xml"}
_MAX_SIZE = 512 * 1024


from app.core.internal_auth import check_internal as _check_token


def _check(token: Optional[str]) -> None:
    _check_token(token)


def _safe(path: str) -> Path:
    p = (Path(path.lstrip("/"))).as_posix()
    if ".." in p.split("/"):
        raise HTTPException(400, "Ruta no permitida")
    full = (_WEB_DIR / p).resolve()
    try:
        full.relative_to(_WEB_DIR.resolve())
    except ValueError:
        raise HTTPException(400, "Ruta fuera del sitio") from None
    if full.suffix.lower() not in _ALLOWED:
        raise HTTPException(400, f"Extensión no permitida «{full.suffix}»")
    return full


@internal.get("/ficheros")
def listar(token: Optional[str] = Header(None, alias="X-CWP-Internal")):
    _check(token)
    if not _WEB_DIR.exists():
        return {"ficheros": []}
    out = []
    for f in sorted(_WEB_DIR.rglob("*")):
        if f.is_file() and f.suffix.lower() in _ALLOWED:
            out.append({"path": f.relative_to(_WEB_DIR).as_posix(),
                        "size": f.stat().st_size})
    return {"ficheros": out}


@internal.get("/fichero")
def leer(path: str, token: Optional[str] = Header(None, alias="X-CWP-Internal")):
    _check(token)
    f = _safe(path)
    if not f.exists():
        raise HTTPException(404, "No encontrado")
    if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".ico"}:
        import base64
        return {"path": path, "content_base64": base64.b64encode(f.read_bytes()).decode()}
    return {"path": path, "contenido": f.read_text(errors="replace")[:100_000]}


class WebFileIn(BaseModel):
    path: str
    contenido: str


@internal.put("/fichero")
def publicar(data: WebFileIn, token: Optional[str] = Header(None, alias="X-CWP-Internal")):
    _check(token)
    f = _safe(data.path)
    content = data.contenido.encode("utf-8")
    if len(content) > _MAX_SIZE:
        raise HTTPException(413, "El fichero supera el límite")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(content)
    return {"ok": True, "path": data.path, "size": len(content)}


@internal.delete("/fichero")
def borrar(path: str, token: Optional[str] = Header(None, alias="X-CWP-Internal")):
    _check(token)
    f = _safe(path)
    if f.exists():
        f.unlink()
    return {"ok": True, "path": path}
