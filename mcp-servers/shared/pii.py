"""Enmascarado PII — solo datos de personas, no identificadores de activo.

La heurística de teléfono no se aplica a toda columna desconocida: solo a
campos que pueden contener un teléfono o texto libre. El resto no se toca
(salvo el email, que no es ambiguo). Un valor enmascarado se sustituye entero.
"""
from __future__ import annotations

import re
from typing import Any

PII_MARKER = "[dato personal]"
PII_STATS_KEY = "pii_enmascarados"

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
# Teléfono plausible (ES / internacional corto). No come concatenaciones de códigos.
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+\d{1,3}[\s.-]?)?(?:[6789]\d{2}[\s.-]?\d{3}[\s.-]?\d{3})(?!\d)"
)
PRINEX_ID_RE = re.compile(
    r"^[A-Z]{2}-\d{3}-\d{3}-\d{3}-[A-Z0-9]{2,4}$",
    re.IGNORECASE,
)

# Identificadores de activo: nunca enmascarar como persona.
ASSET_FIELD_KEYS = frozenset(
    {
        "codigo",
        "id_prinex",
        "idprinex",
        "referencia_catastral",
        "cadastralreference",
        "direccion",
        "direccion_informe",
        "direccion_completa",
        "address",
        "acronymaddress",
        "nameaddress",
        "numberaddress",
        "nombre_via",
        "siglas_via",
        "numero",
        "codigo_postal",
        "postalcode",
        "provincia",
        "province",
        "poblacion",
        "municipio",
        "id_municipio",
        "localidad",
        "referencia",
        "finca_registral",
        "numero_finca_regral",
        "numero_finca_registral",
    }
)

# Campos que identifican a una persona (match exacto del nombre de columna)
PERSON_FIELD_KEYS = frozenset(
    {
        "nombre",
        "primer_apellido",
        "segundo_apellido",
        "identificacion",
        "id_identificacion",
        "telefono",
        "teléfono",
        "telefono_abogado",
        "e_mail",
        "email",
        "nif",
        "dni",
        "cif",
        "cif_deudor",
        "nombre_deudor",
        "nombre_apellidos_lopd",
        "beneficiario_incentivo",
        "contraparte",
        "documento_contraparte",
        "informador",
        "visitador_denominacion",
        "denominacion",
        "procurador",
        "gestor_judicial",
        "gestor",
        "abogado",
        "interviniente",
        "ocupante",
        "titular",
        "deudor",
        "firmante",
        "receptor_incentivo",
        "sancionador",
        "formalizador",
    }
)

# Subcadenas solo en contexto de persona (columnas compuestas)
PERSON_FIELD_SUBSTRINGS = (
    "_nombre",
    "_apellido",
    "_ocupante",
    "_interviniente",
    "_procurador",
    "_deudor",
    "_titular",
    "_firmante",
    "telefono",
    "teléfono",
    "_email",
    "_e_mail",
    "_nif",
    "_dni",
    "_cif",
)

# Columnas donde un teléfono (o texto que lo cite) es plausible.
PHONE_FIELD_SUBSTRINGS = (
    "telefono",
    "teléfono",
    "movil",
    "móvil",
    "contacto",
)
FREE_TEXT_FIELD_SUBSTRINGS = (
    "observaciones",
    "comentario",
    "notas",
    "descripcion",
    "descripción",
)


def _is_asset_field(key: str) -> bool:
    lk = key.lower()
    if lk in ASSET_FIELD_KEYS:
        return True
    if "prinex" in lk or "catastral" in lk or "finca" in lk:
        return True
    if lk.endswith("_via") or lk.endswith("_address"):
        return True
    return False


def _is_person_field(key: str) -> bool:
    lk = key.lower()
    if _is_asset_field(lk):
        return False
    if lk in PERSON_FIELD_KEYS:
        return True
    return any(token in lk for token in PERSON_FIELD_SUBSTRINGS)


def _is_phone_plausible_field(key: str) -> bool:
    lk = key.lower()
    return any(token in lk for token in PHONE_FIELD_SUBSTRINGS + FREE_TEXT_FIELD_SUBSTRINGS)


def _bump(stats: dict[str, int] | None, key: str) -> None:
    if stats is None:
        return
    stats[key] = stats.get(key, 0) + 1


def _wholly_mask(value: str) -> str:
    return PII_MARKER


def _mask_string(key: str, value: str, stats: dict[str, int] | None) -> str:
    if _is_asset_field(key):
        if EMAIL_RE.search(value):
            _bump(stats, key)
            return _wholly_mask(value)
        return value
    if _is_person_field(key):
        _bump(stats, key)
        return _wholly_mask(value)

    has_email = bool(EMAIL_RE.search(value))
    has_phone = False
    if _is_phone_plausible_field(key):
        stripped = value.strip()
        if not PRINEX_ID_RE.match(stripped):
            has_phone = bool(PHONE_RE.search(value))

    if has_email or has_phone:
        _bump(stats, key)
        return _wholly_mask(value)
    return value


def mask_value(key: str, value: Any, stats: dict[str, int] | None = None) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        return _mask_string(key, value, stats)
    if isinstance(value, dict):
        return mask_record(value, stats)
    if isinstance(value, list):
        return [mask_value(key, item, stats) for item in value]
    return value


def mask_record(record: dict[str, Any], stats: dict[str, int] | None = None) -> dict[str, Any]:
    return {k: mask_value(k, v, stats) for k, v in record.items()}


def mask_records(
    records: list[dict[str, Any]], stats: dict[str, int] | None = None
) -> list[dict[str, Any]]:
    return [mask_record(r, stats) for r in records]


def mask_record_with_stats(record: dict[str, Any]) -> tuple[dict[str, Any], dict[str, int]]:
    stats: dict[str, int] = {}
    return mask_record(record, stats), stats


def mask_records_with_stats(
    records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    stats: dict[str, int] = {}
    return mask_records(records, stats), stats


def attach_pii_stats(payload: dict[str, Any], stats: dict[str, int]) -> dict[str, Any]:
    """Añade el recuento de valores enmascarados por columna a la respuesta."""
    out = dict(payload)
    out[PII_STATS_KEY] = dict(stats)
    return out


def merge_pii_stats(*parts: dict[str, Any] | None) -> dict[str, int]:
    merged: dict[str, int] = {}
    for part in parts:
        if not isinstance(part, dict):
            continue
        raw = part.get(PII_STATS_KEY, part)
        if not isinstance(raw, dict):
            continue
        for key, count in raw.items():
            if key == PII_STATS_KEY:
                continue
            try:
                n = int(count)
            except (TypeError, ValueError):
                continue
            if n:
                merged[key] = merged.get(key, 0) + n
    return merged
