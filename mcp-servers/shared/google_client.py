"""Credenciales y clientes de Google (Gmail, Sheets, Docs, Drive) para los MCP de CWP.

Autorización OAuth de usuario (cuenta de Gmail o de Google Workspace):

- ``GOOGLE_AUTH_DIR`` (por defecto ``/data/google``) contiene:
  - ``credentials.json``: cliente OAuth tipo «Aplicación de escritorio» descargado de
    Google Cloud Console.
  - ``token.json``: lo crea ``servers/google_autorizar.py`` tras el consentimiento.
  - ``recursos.json``: alias → id de hojas, documentos y carpetas (lo crea
    ``servers/google_preparar.py``). Los agentes escriben ``registro`` o
    ``plantilla:acta`` en lugar de ids de 44 caracteres.

Sin token, las tools responden ``{"ok": false, "error": "..."}`` con la instrucción
para autorizar; los servidores arrancan igual y CWP puede descubrir sus tools.
"""
from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path
from typing import Any

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive",
]

# Perfiles de token: el de la instalación (Gmail, Sheets, Docs, Drive) y «medios» para Subacuático
# (YouTube, YouTube Analytics, Google Analytics 4 y Search Console), que puede ser otra cuenta de
# Google (p. ej. la cuenta de marca del canal). Se elige con GOOGLE_PERFIL en el servicio.
PERFILES: dict[str, list[str]] = {
    "": SCOPES,
    "medios": [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.force-ssl",
        "https://www.googleapis.com/auth/yt-analytics.readonly",
        "https://www.googleapis.com/auth/analytics.readonly",
        "https://www.googleapis.com/auth/webmasters.readonly",
    ],
}


def perfil() -> str:
    p = os.getenv("GOOGLE_PERFIL", "").strip().lower()
    return p if p in PERFILES else ""


def scopes() -> list[str]:
    return PERFILES[perfil()]


AUTORIZAR_MSG = (
    "Google no está autorizado en CWP. En el equipo de CWP ejecuta "
    "«./cwp-mac.sh google-autorizar» (o «./cwp.sh google-autorizar» en el ZGX) y repite."
)

_lock = threading.Lock()
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{20,}$")
_URL_ID_RE = re.compile(r"/d/([A-Za-z0-9_-]{20,})")


class GoogleNoAutorizado(RuntimeError):
    pass


def auth_dir() -> Path:
    return Path(os.getenv("GOOGLE_AUTH_DIR", "/data/google"))


def token_path() -> Path:
    p = perfil()
    return auth_dir() / (f"token-{p}.json" if p else "token.json")


def credentials_path() -> Path:
    return auth_dir() / "credentials.json"


def recursos_path() -> Path:
    """Alias por empresa (multiempresa) o de la instalación (una sola empresa)."""
    from shared import tenant_ctx

    slug = tenant_ctx.tenant_slug()
    if slug:
        return auth_dir() / "tenants" / slug / "recursos.json"
    return auth_dir() / "recursos.json"


def load_credentials():
    """Credenciales de usuario válidas (refresca y persiste el token si caducó)."""
    from google.oauth2.credentials import Credentials

    from shared import tenant_ctx

    if perfil():
        try:
            redes = tenant_ctx.section("redes") or {}
            yt = redes.get("youtube") or {}
            tok = yt.get("access_token") or yt.get("token")
        except Exception:  # noqa: BLE001
            tok = None
        if tok:
            return Credentials(token=tok)
        return _credenciales_de_fichero(f"Google ({perfil()}) no está autorizado en CWP. Ejecuta "
                                        f"«./cwp-mac.sh google-autorizar-{perfil()}» y repite.")
    ctx = tenant_ctx.current()
    if ctx is not None and not ctx.get("legacy"):
        # Plataforma: la empresa conecta Google desde la consola; CWP envía un token de acceso vigente.
        tok = tenant_ctx.google_token()
        if not tok:
            raise GoogleNoAutorizado(
                "La empresa no ha conectado Google. Un administrador debe hacerlo en "
                "Empresa → Integraciones → Conectar Google."
            )
        return Credentials(token=tok)
    tok = tenant_ctx.google_token()
    if tok:
        return Credentials(token=tok)
    return _credenciales_de_fichero(AUTORIZAR_MSG)


def _credenciales_de_fichero(msg: str):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    AUTORIZAR_MSG = msg
    tp = token_path()
    if not tp.exists():
        raise GoogleNoAutorizado(AUTORIZAR_MSG)
    with _lock:
        creds = Credentials.from_authorized_user_file(str(tp), scopes())
        if not creds.valid:
            if creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as exc:
                    raise GoogleNoAutorizado(
                        f"El token de Google no se pudo renovar ({exc}). {AUTORIZAR_MSG}"
                    ) from exc
                tp.write_text(creds.to_json(), encoding="utf-8")
            else:
                raise GoogleNoAutorizado(AUTORIZAR_MSG)
    return creds


_services: dict[str, Any] = {}


def service(name: str, version: str):
    """Cliente de la API de Google (cacheado; se reconstruye si cambia el token)."""
    from googleapiclient.discovery import build

    creds = load_credentials()
    key = f"{name}:{version}:{creds.token}"
    svc = _services.get(key)
    if svc is None:
        if len(_services) > 16:
            _services.clear()
        svc = build(name, version, credentials=creds, cache_discovery=False)
        _services[key] = svc
    return svc


# ─────────────────────────── alias de recursos ───────────────────────────


def load_recursos() -> dict[str, str]:
    p = recursos_path()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return {str(k).lower(): str(v) for k, v in data.items() if v}


def save_recursos(data: dict[str, str]) -> None:
    p = recursos_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    actual = load_recursos()
    actual.update({k.lower(): v for k, v in data.items()})
    p.write_text(json.dumps(actual, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_id(ref: str, *, tipo: str = "") -> str:
    """Alias («registro», «plantilla:acta»), URL de Google o id → id.

    ``tipo`` añade un prefijo de búsqueda: resolve_id("acta", tipo="plantilla") prueba
    «acta» y «plantilla:acta».
    """
    raw = (ref or "").strip()
    if not raw:
        raise ValueError("Falta el identificador del fichero de Google (id, URL o alias).")
    m = _URL_ID_RE.search(raw)
    if m:
        return m.group(1)
    recursos = load_recursos()
    for key in (raw.lower(), f"{tipo}:{raw}".lower() if tipo else None):
        if key and key in recursos:
            return recursos[key]
    if _ID_RE.match(raw):
        return raw
    disponibles = ", ".join(sorted(recursos)) or "ninguno (ejecuta google-preparar)"
    raise ValueError(f"No conozco «{raw}». Usa un id, una URL o un alias: {disponibles}.")


def error_payload(exc: Exception) -> dict[str, Any]:
    """Error legible para el modelo (sin trazas)."""
    if isinstance(exc, GoogleNoAutorizado):
        return {"ok": False, "error": str(exc), "requiere": "autorizacion_google"}
    try:
        from googleapiclient.errors import HttpError

        if isinstance(exc, HttpError):
            status = getattr(exc.resp, "status", "?")
            try:
                detalle = json.loads(exc.content.decode("utf-8")).get("error", {}).get("message")
            except Exception:  # noqa: BLE001
                detalle = None
            return {"ok": False, "error": f"Google respondió {status}: {detalle or exc}"}
    except ImportError:  # pragma: no cover
        pass
    return {"ok": False, "error": str(exc)}


def estado() -> dict[str, Any]:
    return {
        "credentials_json": credentials_path().exists(),
        "token_json": token_path().exists(),
        "recursos": load_recursos(),
    }
