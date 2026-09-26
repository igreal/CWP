"""Saneado de datos externos antes de entrar al contexto de un ciclo.

Todo lo que aporta un origen externo al motor de ciclos —datos de personas,
payloads y comentarios de aprobaciones, y en el futuro resultados de MCPs de
negocio— se trata como DATOS, nunca como instrucciones. Este módulo elimina
lo que permitiría colar marcado o instrucciones camufladas en el prompt:
etiquetas HTML/XML, caracteres de control y cadenas desmesuradas, de forma
recursiva sobre estructuras JSON.

No intenta detectar prompt injection semántica (eso lo mitiga el system
prompt del motor); acota la superficie sintáctica.
"""
from __future__ import annotations

import re
from typing import Any

# Etiquetas HTML/XML: <b>, </div>, <script …>, <!-- … -->. Acotado para no
# comerse comparaciones legítimas tipo "a < b y c > d".
_TAG_RE = re.compile(r"</?[a-zA-Z!][^<>]{0,500}>")
# Caracteres de control salvo tab, newline y carriage return.
_CTRL_RE = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]")
_MULTISPACE_RE = re.compile(r"[ \t]{2,}")

MAX_TEXT_CHARS = 4000
MAX_KEY_CHARS = 120
MAX_DEPTH = 8


def sanitize_untrusted_text(text: Any, *, max_chars: int = MAX_TEXT_CHARS) -> str:
    cleaned = _CTRL_RE.sub("", str(text))
    cleaned = _TAG_RE.sub(" ", cleaned)
    cleaned = _MULTISPACE_RE.sub(" ", cleaned)
    return cleaned[:max_chars].strip()


def sanitize_untrusted_json(value: Any, *, max_chars: int = MAX_TEXT_CHARS, _depth: int = 0) -> Any:
    """Sanea recursivamente strings dentro de un valor JSON; el resto se conserva."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return sanitize_untrusted_text(value, max_chars=max_chars)
    if _depth >= MAX_DEPTH:
        return sanitize_untrusted_text(value, max_chars=max_chars)
    if isinstance(value, dict):
        return {
            sanitize_untrusted_text(k, max_chars=MAX_KEY_CHARS): sanitize_untrusted_json(
                v, max_chars=max_chars, _depth=_depth + 1
            )
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [sanitize_untrusted_json(v, max_chars=max_chars, _depth=_depth + 1) for v in value]
    return sanitize_untrusted_text(value, max_chars=max_chars)
