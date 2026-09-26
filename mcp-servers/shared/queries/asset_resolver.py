"""Resolución flexible de activos (ID Prinex, fragmento, catastral, geografía)."""
from __future__ import annotations

from typing import Any

from shared.config import db_name
from shared.db import database_exists, fetch_all, fetch_one, table_exists
from shared.pii import attach_pii_stats, mask_records_with_stats, merge_pii_stats
from shared.prinex import extract_codigo, normalize_codigo, sql_like_patterns
from shared.prinex_prefixes import PRINEX_PREFIXES, resolve_prinex_prefix
from shared.queries.search_filters import (
    append_codigo_fragment_conditions,
    append_gdp_address_conditions,
    append_gdp_geo_conditions,
    append_newmmt_address_conditions,
    append_newmmt_geo_conditions,
    looks_like_address_query,
    normalize_address_filter,
    parse_address_query,
    resolve_codigo_match,
)


def _search_newmmt(
    database: str,
    fragment: str,
    limit: int,
    prefix: str | None = None,
    *,
    provincia: str | None = None,
    cp: str | None = None,
    localidad: str | None = None,
    calle: str | None = None,
    codigo_match: str | None = None,
    count_only: bool = False,
) -> tuple[list[dict[str, Any]], int, dict[str, int]]:
    if not database_exists(database) or not table_exists(database, "dbo", "RealEstates"):
        return [], 0, {}
    conditions = ["IsDeleted = 0"]
    params: list[Any] = []
    col = "CAST(Code AS NVARCHAR(200))"
    if prefix:
        conditions.append(f"{col} LIKE ?")
        params.append(f"{prefix}-%")
    append_codigo_fragment_conditions(
        conditions,
        params,
        fragment=fragment,
        match_mode=resolve_codigo_match(codigo_match),
        code_col=col,
        extra_cols=["CadastralReference", "UniqueCodeRealEstate"],
    )
    has_geo = append_newmmt_geo_conditions(conditions, params, provincia=provincia, cp=cp, localidad=localidad)
    has_addr = append_newmmt_address_conditions(conditions, params, calle=calle)
    if not prefix and not fragment and not has_geo and not has_addr:
        return [], 0, {}
    where = " AND ".join(conditions)

    count_row = fetch_one(
        database,
        f"SELECT COUNT(*) AS total FROM dbo.RealEstates WHERE {where}",
        tuple(params),
    )
    total = int((count_row or {}).get("total") or 0)
    if count_only or total == 0:
        return [], total, {}

    rows = fetch_all(
        database,
        f"""
        SELECT TOP ({limit})
            Code AS Codigo,
            Address AS Direccion,
            PostalCode AS CP,
            Province AS Provincia,
            CadastralReference AS ReferenciaCatastral,
            CommercialTechnicalState AS EstadoComercial,
            LegalStatus AS EstadoLegal,
            'NEWMMT.RealEstates' AS source_table
        FROM dbo.RealEstates
        WHERE {where}
        ORDER BY Code
        """,
        tuple(params),
    )
    masked, stats = mask_records_with_stats(rows)
    return masked, total, stats


def _search_gdp(
    database: str,
    fragment: str,
    limit: int,
    prefix: str | None = None,
    *,
    cp: str | None = None,
    localidad: str | None = None,
    calle: str | None = None,
    codigo_match: str | None = None,
    count_only: bool = False,
) -> tuple[list[dict[str, Any]], int, dict[str, int]]:
    if not database_exists(database) or not table_exists(database, "dbo", "INMUEBLE"):
        return [], 0, {}
    conditions: list[str] = []
    params: list[Any] = []
    col = "CAST(ID_PRINEX AS NVARCHAR(200))"
    if prefix:
        conditions.append(f"{col} LIKE ?")
        params.append(f"{prefix}-%")
    append_codigo_fragment_conditions(
        conditions,
        params,
        fragment=fragment,
        match_mode=resolve_codigo_match(codigo_match),
        code_col=col,
        extra_cols=["REFERENCIA_CATASTRAL"],
    )
    has_geo = append_gdp_geo_conditions(conditions, params, cp=cp, localidad=localidad)
    has_addr = append_gdp_address_conditions(conditions, params, calle=calle)
    if not prefix and not fragment and not has_geo and not has_addr:
        return [], 0, {}
    where = " AND ".join(conditions)
    count_row = fetch_one(
        database,
        f"SELECT COUNT(*) AS total FROM dbo.INMUEBLE WHERE {where}",
        tuple(params),
    )
    total = int((count_row or {}).get("total") or 0)
    if count_only or total == 0:
        return [], total, {}

    rows = fetch_all(
        database,
        f"""
        SELECT TOP ({limit})
            ID_PRINEX AS Codigo,
            NOMBRE_VIA AS Direccion,
            CODIGO_POSTAL AS CP,
            REFERENCIA_CATASTRAL AS ReferenciaCatastral,
            'GDP.INMUEBLE' AS source_table
        FROM dbo.INMUEBLE
        WHERE {where}
        ORDER BY ID_PRINEX
        """,
        tuple(params),
    )
    masked, stats = mask_records_with_stats(rows)
    return masked, total, stats


def _dedupe_matches(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for item in items:
        code = (item.get("Codigo") or "").strip()
        if not code or code in seen:
            continue
        seen.add(code)
        out.append(item)
    return out


def _has_geo_filters(provincia: str | None, cp: str | None, localidad: str | None) -> bool:
    return bool((provincia or "").strip() or (cp or "").strip() or (localidad or "").strip())


def _search_by_address(
    calle: str,
    *,
    provincia: str | None = None,
    cp: str | None = None,
    localidad: str | None = None,
    limit: int = 10,
) -> tuple[list[dict[str, Any]], str]:
    """Búsqueda unificada por dirección postal en NewMMT + GDP."""
    newmmt_db = db_name("DB_NEWMMT", "ALS_NEWMMT")
    gdp_db = db_name("DB_GDP", "ALS_GDP")
    matches = _dedupe_matches(
        _search_newmmt(
            newmmt_db,
            "",
            limit,
            provincia=provincia,
            cp=cp,
            localidad=localidad,
            calle=calle,
        )[0]
        + _search_gdp(
            gdp_db,
            "",
            limit,
            cp=cp,
            localidad=localidad,
            calle=calle,
        )[0]
    )
    return matches, normalize_address_filter(calle)


def resolve_asset_id(query: str, limit: int = 10) -> dict[str, Any]:
    """Normaliza y resuelve un activo por ID Prinex, fragmento, ref. catastral o dirección postal."""
    raw = (query or "").strip()
    if not raw:
        return {
            "ok": False,
            "query": "",
            "normalized_id": None,
            "exists": False,
            "ambiguous": False,
            "matches": [],
            "search_mode": None,
            "error": "El identificador es obligatorio y no puede estar vacío",
            "message": "El identificador es obligatorio y no puede estar vacío",
        }

    limit = min(max(limit, 1), 50)
    extracted = extract_codigo(raw)
    search_mode = "codigo"
    calle_used: str | None = None
    localidad_used: str | None = None
    provincia_used: str | None = None
    matches: list[dict[str, Any]] = []

    if extracted:
        fragment = extracted
        newmmt_db = db_name("DB_NEWMMT", "ALS_NEWMMT")
        gdp_db = db_name("DB_GDP", "ALS_GDP")
        matches = _dedupe_matches(
            _search_newmmt(newmmt_db, fragment, limit)[0] + _search_gdp(gdp_db, fragment, limit)[0]
        )
    else:
        address_like = looks_like_address_query(raw)
        if address_like:
            calle, parsed_loc, parsed_prov = parse_address_query(raw)
            calle_used = calle or raw
            localidad_used = parsed_loc
            provincia_used = parsed_prov
            matches, calle_used = _search_by_address(
                calle_used,
                provincia=provincia_used,
                localidad=localidad_used,
                limit=limit,
            )
            search_mode = "calle"

        if not matches:
            fragment = normalize_codigo(raw).replace(" ", "")
            newmmt_db = db_name("DB_NEWMMT", "ALS_NEWMMT")
            gdp_db = db_name("DB_GDP", "ALS_GDP")
            matches = _dedupe_matches(
                _search_newmmt(newmmt_db, fragment, limit)[0] + _search_gdp(gdp_db, fragment, limit)[0]
            )
            search_mode = "codigo"

        if not matches and not address_like and looks_like_address_query(raw):
            calle, parsed_loc, parsed_prov = parse_address_query(raw)
            calle_used = calle or raw
            localidad_used = parsed_loc
            provincia_used = parsed_prov
            matches, calle_used = _search_by_address(
                calle_used,
                provincia=provincia_used,
                localidad=localidad_used,
                limit=limit,
            )
            search_mode = "calle"

    fragment = extracted or normalize_codigo(raw).replace(" ", "")
    normalized = None
    if extracted:
        exact, like_full, like_suffix = sql_like_patterns(fragment)
        for m in matches:
            code = normalize_codigo(str(m.get("Codigo") or ""))
            if code == exact or like_suffix.strip("%") in code.replace("-", ""):
                normalized = code
                break
    if not normalized and len(matches) == 1:
        normalized = normalize_codigo(str(matches[0].get("Codigo") or ""))

    return attach_pii_stats(
        {
            "query": raw,
            "normalized_id": normalized,
            "exists": bool(normalized or matches),
            "ambiguous": len(matches) > 1 and normalized is None,
            "matches": matches[:limit],
            "search_fragment": fragment if search_mode == "codigo" else None,
            "search_mode": search_mode,
            "calle": calle_used,
            "localidad": localidad_used,
            "provincia": provincia_used,
            "message": None
            if matches
            else f"No se encontraron activos para «{raw}».",
        },
        {},
    )


def search_activos_filtered(
    codigo_fragment: str = "",
    prefijo: str | None = None,
    tipologia: str | None = None,
    provincia: str | None = None,
    cp: str | None = None,
    localidad: str | None = None,
    calle: str | None = None,
    codigo_match: str | None = None,
    count_only: bool = False,
    limit: int = 20,
) -> dict[str, Any]:
    """Búsqueda por fragmento, prefijo AP/VI, provincia, CP, localidad, calle y modo de coincidencia."""
    limit = min(max(limit, 1), 50)
    prefix_code, prefix_label = resolve_prinex_prefix(prefijo, tipologia)
    match_mode = resolve_codigo_match(codigo_match)
    geo = _has_geo_filters(provincia, cp, localidad)
    calle_val = (calle or "").strip()

    raw = (codigo_fragment or "").strip()
    extracted = extract_codigo(raw) if raw else None
    fragment = ""
    if extracted:
        fragment = extracted
        if not prefix_code and "-" in extracted:
            head = extracted.split("-", 1)[0]
            if head in PRINEX_PREFIXES:
                prefix_code = head
                prefix_label = str(PRINEX_PREFIXES[head]["label"])
    elif raw:
        fragment = normalize_codigo(raw).replace(" ", "")

    if not prefix_code and not fragment and not geo and not calle_val:
        known = ", ".join(f"{k}={v['label']}" for k, v in PRINEX_PREFIXES.items())
        return {
            "fragment": "",
            "prefijo": None,
            "tipologia_resuelta": None,
            "provincia": None,
            "cp": None,
            "localidad": None,
            "calle": None,
            "codigo_match": match_mode,
            "activos": [],
            "total": 0,
            "ambiguous": False,
            "count_only": count_only,
            "message": (
                f"Indica fragmento de código, prefijo/tipología ({known}), "
                "calle/dirección y/o filtro geográfico (provincia, CP o localidad)."
            ),
        }

    newmmt_db = db_name("DB_NEWMMT", "ALS_NEWMMT")
    gdp_db = db_name("DB_GDP", "ALS_GDP")

    newmmt_rows, newmmt_total, newmmt_stats = _search_newmmt(
        newmmt_db,
        fragment,
        limit,
        prefix_code,
        provincia=provincia,
        cp=cp,
        localidad=localidad,
        calle=calle_val or None,
        codigo_match=match_mode,
        count_only=count_only,
    )

    gdp_rows: list[dict[str, Any]] = []
    gdp_total = 0
    gdp_stats: dict[str, int] = {}
    if not (provincia or "").strip():
        gdp_rows, gdp_total, gdp_stats = _search_gdp(
            gdp_db,
            fragment,
            limit,
            prefix_code,
            cp=cp,
            localidad=localidad,
            calle=calle_val or None,
            codigo_match=match_mode,
            count_only=count_only,
        )

    if count_only:
        total = max(newmmt_total, gdp_total)
        matches: list[dict[str, Any]] = []
    else:
        matches = _dedupe_matches(newmmt_rows + gdp_rows)
        total = max(newmmt_total, gdp_total, len(matches))

    filters_applied = {
        "fragment": fragment or None,
        "prefijo": prefix_code,
        "tipologia_resuelta": prefix_label,
        "provincia": (provincia or "").strip() or None,
        "cp": (cp or "").strip() or None,
        "localidad": (localidad or "").strip() or None,
        "calle": calle_val or None,
        "codigo_match": match_mode,
    }

    msg = None
    if total == 0:
        scope_parts = [prefix_label] if prefix_label else []
        if filters_applied["calle"]:
            scope_parts.append(f"«{filters_applied['calle']}»")
        if filters_applied["provincia"]:
            scope_parts.append(filters_applied["provincia"])
        if filters_applied["localidad"]:
            scope_parts.append(filters_applied["localidad"])
        if filters_applied["cp"]:
            scope_parts.append(f"CP {filters_applied['cp']}")
        scope = " ".join(scope_parts) or "activos"
        frag_txt = f" con «{fragment}»" if fragment else ""
        match_txt = f" ({match_mode})" if fragment and match_mode != "contains" else ""
        msg = f"No hay {scope}{frag_txt}{match_txt} en las bases consultadas."

    return attach_pii_stats(
        {
            **filters_applied,
            "activos": matches[:limit] if not count_only else [],
            "total": total,
            "ambiguous": total > 1,
            "count_only": count_only,
            "message": msg,
        },
        merge_pii_stats(newmmt_stats, gdp_stats),
    )


def search_activos_extended(query: str, limit: int = 20) -> dict[str, Any]:
    """Búsqueda unificada NewMMT + GDP (compatibilidad: solo fragmento)."""
    data = search_activos_filtered(codigo_fragment=query, limit=limit)
    if data.get("activos") or data.get("total"):
        return data
    legacy = resolve_asset_id(query, limit=limit)
    return {
        "fragment": legacy.get("search_fragment") or query,
        "prefijo": None,
        "tipologia_resuelta": None,
        "activos": legacy.get("matches") or [],
        "total": len(legacy.get("matches") or []),
        "ambiguous": legacy.get("ambiguous"),
        "message": legacy.get("message"),
    }
