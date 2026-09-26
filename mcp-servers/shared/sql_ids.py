"""Validación de identificadores de negocio para cláusulas IN parametrizadas."""
from __future__ import annotations

import json
import re
from typing import Any

from shared.published_examples import markers_in_value, published_examples_error

MAX_IDS = 200

SAREB_ID_RE = re.compile(r"^\d{1,20}$")
CODIGO_INMUEBLE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,79}$")
SQL_IDENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")

_KIND_RE = {
    "sareb": SAREB_ID_RE,
    "codigo_inmueble": CODIGO_INMUEBLE_RE,
}


class IdListError(ValueError):
    """Lista de IDs vacía, demasiado grande o con valores rechazados."""


def _mostrar_rechazado(value: str) -> str:
    """El valor tiene que sobrevivir al saneado de traza, que come <etiquetas>."""
    return "«" + str(value).replace("<", "‹").replace(">", "›") + "»"


def require_identifier(raw: Any, nombre: str = "identificador") -> str:
    """Un identificador obligatorio no puede llegar vacío: eso no es «sin datos»."""
    if raw is None or str(raw).strip() == "":
        raise IdListError(f"{nombre} es obligatorio y no puede estar vacío")
    hits = markers_in_value(raw)
    if hits:
        raise IdListError(published_examples_error(hits))
    return str(raw)


def sql_ident(name: str) -> str:
    """Nombre de base/esquema/tabla para interpolar. Rechaza cualquier otro carácter."""
    value = (name or "").strip()
    if not SQL_IDENT_RE.fullmatch(value):
        raise IdListError(f"Nombre de objeto SQL no válido: {name!r}")
    return f"[{value}]"


def parse_id_list(raw: Any) -> list[str]:
    """Acepta lista, JSON o texto separado por coma/espacio/punto y coma."""
    if raw is None:
        return []
    if isinstance(raw, (list, tuple)):
        return [str(item).strip().strip("'\"") for item in raw if str(item).strip()]
    text = str(raw).strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list):
            return [str(item).strip().strip("'\"") for item in parsed if str(item).strip()]
    return [part.strip().strip("'\"") for part in re.split(r"[,;\s]+", text) if part.strip()]


def dedupe_keep_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        out.append(value)
    return out


def validate_ids(raw: Any, kind: str, *, max_ids: int = MAX_IDS) -> list[str]:
    """Fail-closed: si hay alguno inválido o la lista está vacía, no se consulta."""
    pattern = _KIND_RE.get(kind)
    if pattern is None:
        raise IdListError(f"Tipo de identificador no soportado: {kind}")
    ids = dedupe_keep_order(parse_id_list(raw))
    if not ids:
        raise IdListError("La lista de identificadores está vacía. Sin filtro no se consulta.")
    hits = markers_in_value(ids) or markers_in_value(raw)
    if hits:
        raise IdListError(published_examples_error(hits))
    if len(ids) > max_ids:
        raise IdListError(f"Demasiados identificadores ({len(ids)}). Máximo {max_ids}.")
    rejected = [value for value in ids if not pattern.fullmatch(value)]
    if rejected:
        muestra = ", ".join(_mostrar_rechazado(value) for value in rejected[:8])
        extra = f" (+{len(rejected) - 8})" if len(rejected) > 8 else ""
        raise IdListError(f"Identificadores no válidos ({kind}): {muestra}{extra}")
    return ids


def in_placeholders(count: int) -> str:
    if count < 1:
        raise IdListError("IN parametrizado requiere al menos un valor.")
    return ",".join("?" * count)
