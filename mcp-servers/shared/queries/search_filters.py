"""Filtros reutilizables para búsqueda de activos (código, geografía y dirección)."""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Literal

CodigoMatch = Literal["contains", "suffix", "prefix"]

_CODIGO_MATCHES = frozenset({"contains", "suffix", "prefix"})

_STREET_HINTS = re.compile(
    r"\b("
    r"calle|cl\.?|c/|avenida|av\.?|avda\.?|paseo|ps\.?|plaza|pl\.?|"
    r"camino|carretera|ctra\.?|ronda|glorieta|traves[ií]a|trav\.?|"
    r"gran\s+v[ií]a|urbanizaci[oó]n|ur\.?|pol[ií]gono|pg\.?"
    r")\b",
    re.IGNORECASE,
)

_ADDRESS_PREFIXES = (
    "CALLE ",
    "CL ",
    "C/ ",
    "AVENIDA ",
    "AV ",
    "AVDA ",
    "PASEO ",
    "PS ",
    "PLAZA ",
    "PL ",
    "CAMINO ",
    "CM ",
    "CARRETERA ",
    "CTRA ",
    "RONDA ",
    "GLORIETA ",
    "TRAVESIA ",
    "TRAV ",
    "URBANIZACION ",
    "UR ",
    "POLIGONO ",
    "PG ",
)


def normalize_geo_filter(value: str) -> str:
    """Normaliza texto geográfico para comparación insensible a acentos."""
    raw = (value or "").strip().upper()
    if not raw:
        return ""
    decomposed = unicodedata.normalize("NFD", raw)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def normalize_address_filter(value: str) -> str:
    """Normaliza texto de calle/dirección para búsqueda LIKE."""
    raw = (value or "").strip()
    if not raw:
        return ""
    cleaned = normalize_geo_filter(raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    for prefix in _ADDRESS_PREFIXES:
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :].strip()
            break
    return cleaned


def looks_like_address_query(text: str, *, has_prinex_code: bool = False) -> bool:
    """Heurística: ¿el texto parece una dirección postal y no un ID Prinex?"""
    if has_prinex_code:
        return False
    t = (text or "").strip()
    if len(t) < 3:
        return False
    compact = re.sub(r"\s+", "", t)
    if compact.isdigit():
        return False
    if _STREET_HINTS.search(t):
        return True
    letters = sum(1 for c in t if c.isalpha())
    if letters >= 4 and (" " in t or re.search(r"\d", t)):
        return True
    return False


def parse_address_query(raw: str) -> tuple[str, str | None, str | None]:
    """Extrae calle y localidad/provincia de consultas tipo «Gran Vía 12, Madrid»."""
    text = (raw or "").strip()
    if not text:
        return "", None, None

    calle = text
    localidad: str | None = None
    provincia: str | None = None

    en_match = re.search(r"\ben\s+([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ\s\-']{1,60})\s*$", text, re.IGNORECASE)
    if en_match:
        localidad = en_match.group(1).strip()
        calle = text[: en_match.start()].strip().rstrip(",").strip()

    parts = [p.strip() for p in text.split(",") if p.strip()]
    if len(parts) >= 2 and not en_match:
        calle = parts[0]
        tail = parts[-1]
        if len(tail.split()) <= 3:
            localidad = tail

    return calle, localidad, provincia


def resolve_codigo_match(value: str | None) -> CodigoMatch:
    mode = (value or "contains").strip().lower()
    return mode if mode in _CODIGO_MATCHES else "contains"


def append_codigo_fragment_conditions(
    conditions: list[str],
    params: list[Any],
    *,
    fragment: str,
    match_mode: CodigoMatch,
    code_col: str,
    extra_cols: list[str] | None = None,
) -> None:
    """Añade condiciones LIKE para fragmento de código Prinex."""
    frag = (fragment or "").strip()
    if not frag:
        return

    code_parts: list[str] = []
    code_params: list[Any] = []

    if match_mode == "suffix":
        code_parts.append(f"{code_col} LIKE ?")
        code_params.append(f"%-{frag}")
        code_parts.append(f"REPLACE({code_col}, '-', '') LIKE ?")
        code_params.append(f"%{frag}")
    elif match_mode == "prefix":
        code_parts.append(f"{code_col} LIKE ?")
        code_params.append(f"{frag}%")
        code_parts.append(f"{code_col} LIKE ?")
        code_params.append(f"{frag}-%")
    else:
        like = f"%{frag}%"
        code_parts.append(f"{code_col} LIKE ?")
        code_params.append(like)

    extra = extra_cols or []
    for col in extra:
        if match_mode == "suffix":
            code_parts.append(f"CAST({col} AS NVARCHAR(200)) LIKE ?")
            code_params.append(f"%-{frag}")
            code_parts.append(f"REPLACE(CAST({col} AS NVARCHAR(200)), '-', '') LIKE ?")
            code_params.append(f"%{frag}")
        elif match_mode == "prefix":
            code_parts.append(f"CAST({col} AS NVARCHAR(200)) LIKE ?")
            code_params.append(f"{frag}%")
        else:
            code_parts.append(f"CAST({col} AS NVARCHAR(200)) LIKE ?")
            code_params.append(f"%{frag}%")

    conditions.append(f"({' OR '.join(code_parts)})")
    params.extend(code_params)


def append_newmmt_geo_conditions(
    conditions: list[str],
    params: list[Any],
    *,
    provincia: str | None,
    cp: str | None,
    localidad: str | None,
) -> bool:
    """Filtros geográficos sobre RealEstates. Devuelve True si hay algún filtro geo."""
    has_geo = False
    prov = normalize_geo_filter(provincia or "")
    if prov:
        has_geo = True
        conditions.append("UPPER(LTRIM(RTRIM(Province))) LIKE ?")
        params.append(f"%{prov}%")
    cp_val = re.sub(r"\s+", "", (cp or "").strip())
    if cp_val:
        has_geo = True
        conditions.append("REPLACE(CAST(PostalCode AS NVARCHAR(20)), ' ', '') LIKE ?")
        params.append(f"%{cp_val}%")
    loc = normalize_geo_filter(localidad or "")
    if loc:
        has_geo = True
        conditions.append(
            "("
            "UPPER(LTRIM(RTRIM(Address))) LIKE ? OR "
            "UPPER(LTRIM(RTRIM(PropertyRegistrationLocation))) LIKE ? OR "
            "UPPER(LTRIM(RTRIM(Province))) LIKE ?"
            ")"
        )
        like = f"%{loc}%"
        params.extend([like, like, like])
    return has_geo


def append_newmmt_zona_lote_conditions(
    conditions: list[str],
    params: list[Any],
    *,
    provincia: str | None,
    cp: str | None,
    localidad: str | None,
) -> bool:
    """Filtro geo para lote de zona: CP de 5 dígitos por igualdad, no LIKE %cp%."""
    has_geo = False
    prov = normalize_geo_filter(provincia or "")
    if prov:
        has_geo = True
        conditions.append("UPPER(LTRIM(RTRIM(Province))) LIKE ?")
        params.append(f"%{prov}%")

    cp_digits = re.sub(r"\D", "", cp or "")
    loc_raw = (localidad or "").strip()
    loc_digits = re.sub(r"\D", "", loc_raw)
    if not cp_digits and len(loc_digits) == 5 and loc_digits == re.sub(r"\s+", "", loc_raw):
        cp_digits = loc_digits
        loc_raw = ""

    if cp_digits:
        has_geo = True
        postal = "REPLACE(CAST(PostalCode AS NVARCHAR(20)), ' ', '')"
        if len(cp_digits) == 5:
            conditions.append(f"{postal} = ?")
            params.append(cp_digits)
        else:
            conditions.append(f"{postal} LIKE ?")
            params.append(f"%{cp_digits}%")

    loc = normalize_geo_filter(loc_raw)
    if loc:
        has_geo = True
        conditions.append(
            "("
            "UPPER(LTRIM(RTRIM(Address))) LIKE ? OR "
            "UPPER(LTRIM(RTRIM(PropertyRegistrationLocation))) LIKE ? OR "
            "UPPER(LTRIM(RTRIM(Province))) LIKE ?"
            ")"
        )
        like = f"%{loc}%"
        params.extend([like, like, like])
    return has_geo


def append_newmmt_address_conditions(
    conditions: list[str],
    params: list[Any],
    *,
    calle: str | None,
) -> bool:
    """Filtro por dirección postal en RealEstates."""
    addr = normalize_address_filter(calle or "")
    if not addr:
        return False
    like = f"%{addr}%"
    conditions.append(
        "("
        "UPPER(LTRIM(RTRIM(Address))) LIKE ? OR "
        "UPPER(LTRIM(RTRIM(NameAddress))) LIKE ? OR "
        "UPPER(LTRIM(RTRIM(ISNULL(AcronymAddress, ''))) + ' ' + LTRIM(RTRIM(ISNULL(NameAddress, '')))) LIKE ? OR "
        "UPPER("
        "LTRIM(RTRIM(ISNULL(AcronymAddress, ''))) + ' ' + "
        "LTRIM(RTRIM(ISNULL(NameAddress, ''))) + ' ' + "
        "LTRIM(RTRIM(ISNULL(CAST(NumberAddress AS NVARCHAR(20)), '')))"
        ") LIKE ?"
        ")"
    )
    params.extend([like, like, like, like])
    return True


def append_gdp_address_conditions(
    conditions: list[str],
    params: list[Any],
    *,
    calle: str | None,
) -> bool:
    """Filtro por vía en GDP.INMUEBLE."""
    addr = normalize_address_filter(calle or "")
    if not addr:
        return False
    like = f"%{addr}%"
    conditions.append(
        "("
        "UPPER(LTRIM(RTRIM(NOMBRE_VIA))) LIKE ? OR "
        "UPPER(LTRIM(RTRIM(ISNULL(SIGLAS_VIA, ''))) + ' ' + LTRIM(RTRIM(ISNULL(NOMBRE_VIA, '')))) LIKE ? OR "
        "UPPER("
        "LTRIM(RTRIM(ISNULL(SIGLAS_VIA, ''))) + ' ' + "
        "LTRIM(RTRIM(ISNULL(NOMBRE_VIA, ''))) + ' ' + "
        "LTRIM(RTRIM(ISNULL(CAST(NUMERO AS NVARCHAR(20)), '')))"
        ") LIKE ?"
        ")"
    )
    params.extend([like, like, like])
    return True


def append_gdp_geo_conditions(
    conditions: list[str],
    params: list[Any],
    *,
    cp: str | None,
    localidad: str | None,
) -> bool:
    """Filtros geo en GDP.INMUEBLE (CP y texto en vía)."""
    has_geo = False
    cp_val = re.sub(r"\s+", "", (cp or "").strip())
    if cp_val:
        has_geo = True
        conditions.append("REPLACE(CAST(CODIGO_POSTAL AS NVARCHAR(20)), ' ', '') LIKE ?")
        params.append(f"%{cp_val}%")
    loc = normalize_geo_filter(localidad or "")
    if loc:
        has_geo = True
        conditions.append(
            "("
            "UPPER(LTRIM(RTRIM(NOMBRE_VIA))) LIKE ? OR "
            "UPPER(LTRIM(RTRIM(SIGLAS_VIA))) LIKE ?"
            ")"
        )
        like = f"%{loc}%"
        params.extend([like, like])
    return has_geo
