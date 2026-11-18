"""CWP10 G14 · proveedor de secretos: HashiCorp Vault embebido o local.

Orden de resolución: (1) Vault KV v2 si VAULT_ADDR+VAULT_TOKEN están
configurados y el vault responde; (2) variable de entorno; (3) None.

El servicio `vault` del compose corre en modo dev en PRE; en PRO se monta
config con file backend + TLS. Las referencias en BD guardan `vault:<path>#<key>`
y aquí se resuelven.
"""
from __future__ import annotations

import json
import os
import urllib.request

from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger("cwp.vault")

_VAULT_ADDR = (os.getenv("VAULT_ADDR") or "").rstrip("/")
_VAULT_TOKEN = os.getenv("VAULT_TOKEN") or ""
_VAULT_MOUNT = os.getenv("VAULT_MOUNT", "cwp")
_reachable: bool | None = None


def _kv(path: str) -> dict | None:
    global _reachable
    if not _VAULT_ADDR or not _VAULT_TOKEN:
        return None
    req = urllib.request.Request(
        f"{_VAULT_ADDR}/v1/{_VAULT_MOUNT}/data/{path}",
        headers={"X-Vault-Token": _VAULT_TOKEN},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            _reachable = True
            return json.loads(resp.read())["data"]["data"]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            _reachable = True
            return None
        raise
    except Exception:  # noqa: BLE001 — vault caído: degradar a env, no tumbar
        _reachable = False
        return None


def put_secret(path: str, data: dict) -> bool:
    """Escribe un secreto en KV v2 (vault:<path>#<key>). False si vault no responde."""
    if not _VAULT_ADDR or not _VAULT_TOKEN:
        return False
    req = urllib.request.Request(
        f"{_VAULT_ADDR}/v1/{_VAULT_MOUNT}/data/{path}",
        data=json.dumps({"data": data}).encode(),
        headers={"X-Vault-Token": _VAULT_TOKEN, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5):
            return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("Vault: no se pudo escribir", extra_data={"path": path, "error": str(exc)})
        return False


def get_secret(path: str, key: str, default: str | None = None) -> str | None:
    """Resuelve ``vault:<path>#<key>``. Fallback: variable de entorno ``key``."""
    kv = _kv(path)
    if kv and key in kv:
        return kv[key]
    return os.getenv(key, default)


def resolve_ref(ref: str, default: str | None = None) -> str | None:
    """``vault:agentes/x#api_key`` → valor; lo que no es ref vault pasa tal cual."""
    if not ref.startswith("vault:") or "#" not in ref:
        return ref
    path, key = ref[6:].split("#", 1)
    return get_secret(path, key, default)


def status() -> dict:
    """Estado del proveedor para diagnóstico (no expone valores)."""
    global _reachable
    if _reachable is None:
        _kv("__ping__")
    return {
        "configured": bool(_VAULT_ADDR and _VAULT_TOKEN),
        "reachable": bool(_reachable),
        "addr": _VAULT_ADDR or None,
        "mount": _VAULT_MOUNT,
    }
