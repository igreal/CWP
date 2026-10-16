"""Cliente mínimo de la API REST de WordPress (contraseñas de aplicación).

Variables: ``WP_URL`` (https://www.subacuatico.com), ``WP_USER``, ``WP_APP_PASSWORD``.
Lo usan MCP-WORDPRESS y, para obtener URLs públicas de medios, MCP-META.
"""
from __future__ import annotations

import mimetypes
import os
from pathlib import Path
from typing import Any, Optional

import httpx


class WordPressNoConfigurado(RuntimeError):
    pass


def configurado() -> bool:
    return bool(os.getenv("WP_URL") and os.getenv("WP_USER") and os.getenv("WP_APP_PASSWORD"))


def base() -> str:
    url = os.getenv("WP_URL", "").rstrip("/")
    if not configurado():
        raise WordPressNoConfigurado(
            "WordPress no está configurado: define WP_URL, WP_USER y WP_APP_PASSWORD en .env.mac "
            "(Usuarios → Perfil → Contraseñas de aplicación) y reinicia mcp-wordpress.")
    return url


def _client(transport: Optional[httpx.BaseTransport] = None) -> httpx.Client:
    return httpx.Client(base_url=base(), auth=(os.getenv("WP_USER", ""), os.getenv("WP_APP_PASSWORD", "").replace(" ", "")),
                        timeout=60, transport=transport or _TRANSPORT, follow_redirects=True,
                        headers={"User-Agent": "CWP-Subacuatico/1.0"})


_TRANSPORT: Optional[httpx.BaseTransport] = None  # los tests inyectan un MockTransport


def set_transport(t: Optional[httpx.BaseTransport]) -> None:
    global _TRANSPORT
    _TRANSPORT = t


def call(method: str, path: str, *, params: Optional[dict] = None, json: Any = None,
         content: Optional[bytes] = None, headers: Optional[dict] = None) -> Any:
    ruta = path if path.startswith("/wp-json") else f"/wp-json/wp/v2{path}"
    with _client() as c:
        r = c.request(method, ruta, params=params, json=json, content=content, headers=headers)
        r.raise_for_status()
        return r.json() if r.content else {}


def subir_medio(fichero: Path, *, titulo: str = "", alt: str = "", pieza: str = "") -> dict[str, Any]:
    tipo = mimetypes.guess_type(fichero.name)[0] or "application/octet-stream"
    nombre = f"{pieza.lower()}-{fichero.name}" if pieza else fichero.name
    data = call("POST", "/media", content=fichero.read_bytes(),
                headers={"Content-Type": tipo, "Content-Disposition": f'attachment; filename="{nombre}"'})
    if titulo or alt:
        data = call("POST", f"/media/{data['id']}", json={k: v for k, v in {"title": titulo, "alt_text": alt}.items() if v})
    return {"id": data["id"], "url": data.get("source_url"), "tipo": data.get("mime_type"), "pagina": data.get("link")}
