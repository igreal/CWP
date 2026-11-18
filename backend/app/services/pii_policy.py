"""Política PII compartida — activo visible, personas enmascaradas."""
from __future__ import annotations

import re

PII_MARKER_TEXT = "[dato personal]"
PII_MARKER_HTML = '<span class="pii-mask">[dato personal]</span>'

# ID Prinex completo o fragmento con prefijo VI-/PZ- etc.
PRINEX_TOKEN_RE = re.compile(
    r"\b[A-Z]{2}-\d{3}-\d{3}-\d{3}-[A-Z0-9]{2,4}\b",
    re.IGNORECASE,
)
POSTAL_CODE_RE = re.compile(r"\b\d{5}\b")
CATASTRAL_RE = re.compile(r"\b[0-9A-Z]{14,25}\b")

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# Móvil/fijo ES: 9 dígitos empezando por 6-9, opcional +34
PHONE_RE = re.compile(r"(?<!\d)(?:\+34[\s.-]?)?[6789]\d{2}[\s.-]?\d{3}[\s.-]?\d{3}(?!\d)")
NIF_RE = re.compile(r"\b\d{8}[A-Za-z]\b|\b[XYZxyz]\d{7}[A-Za-z]\b")

_PLACEHOLDER_PREFIX = "\x00PII_SAFE_"
_PLACEHOLDER_SUFFIX = "\x00"


def _protect_asset_tokens(text: str) -> tuple[str, dict[str, str]]:
    """Sustituye tokens de activo por placeholders antes de regex agresivos."""
    protected: dict[str, str] = {}
    idx = 0

    def _stash(match: re.Match[str]) -> str:
        nonlocal idx
        key = f"{_PLACEHOLDER_PREFIX}{idx}{_PLACEHOLDER_SUFFIX}"
        protected[key] = match.group(0)
        idx += 1
        return key

    for pattern in (PRINEX_TOKEN_RE, CATASTRAL_RE, POSTAL_CODE_RE):
        text = pattern.sub(_stash, text)
    return text, protected


def _restore_protected(text: str, protected: dict[str, str]) -> str:
    for key, value in protected.items():
        text = text.replace(key, value)
    return text


def mask_person_patterns_in_text(text: str, *, html: bool = False) -> str:
    """Enmascara solo patrones claros de persona; preserva activo."""
    if not text:
        return text
    marker = PII_MARKER_HTML if html else PII_MARKER_TEXT
    safe, protected = _protect_asset_tokens(text)
    safe = EMAIL_RE.sub(marker, safe)
    safe = NIF_RE.sub(marker, safe)
    safe = PHONE_RE.sub(marker, safe)
    return _restore_protected(safe, protected)
