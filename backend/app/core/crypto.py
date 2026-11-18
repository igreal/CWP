"""Cifrado simétrico de secretos guardados en BD (claves de LLM, tokens OAuth).

Fernet (AES-128-CBC + HMAC). La clave sale de ``CWP_SECRETS_KEY`` (recomendado, 32+
caracteres, distinta del JWT) o, en su defecto, de ``JWT_SECRET``. Cambiar la clave
invalida los secretos guardados: hay que volver a introducirlos.
"""
from __future__ import annotations

import base64
import hashlib
import json
from functools import lru_cache
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    raw = (getattr(settings, "CWP_SECRETS_KEY", "") or "").strip() or settings.JWT_SECRET
    key = base64.urlsafe_b64encode(hashlib.sha256(("cwp-secrets:" + raw).encode()).digest())
    return Fernet(key)


def encrypt_str(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_str(token: str | None) -> str | None:
    if not token:
        return None
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return None


def encrypt_json(data: Any) -> str | None:
    return encrypt_str(json.dumps(data, ensure_ascii=False)) if data is not None else None


def decrypt_json(token: str | None) -> Any:
    raw = decrypt_str(token)
    return json.loads(raw) if raw else None


def mask_secret(value: str | None) -> str | None:
    if not value:
        return None
    return ("•" * 8) + value[-4:] if len(value) > 8 else "••••"
