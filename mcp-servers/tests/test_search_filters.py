"""Tests de filtros de búsqueda de activos."""
from __future__ import annotations

from shared.queries.search_filters import (
    append_codigo_fragment_conditions,
    append_gdp_address_conditions,
    append_newmmt_address_conditions,
    append_newmmt_zona_lote_conditions,
    looks_like_address_query,
    normalize_address_filter,
    normalize_geo_filter,
    parse_address_query,
    resolve_codigo_match,
)


def test_normalize_geo_filter_strips_accents():
    assert normalize_geo_filter("Valladolid") == "VALLADOLID"
    assert normalize_geo_filter("Cádiz") == "CADIZ"


def test_resolve_codigo_match_defaults_to_contains():
    assert resolve_codigo_match(None) == "contains"
    assert resolve_codigo_match("invalid") == "contains"
    assert resolve_codigo_match("suffix") == "suffix"


def test_append_codigo_suffix_builds_like_patterns():
    conditions: list[str] = []
    params: list[str] = []
    append_codigo_fragment_conditions(
        conditions,
        params,
        fragment="999",
        match_mode="suffix",
        code_col="CAST(Code AS NVARCHAR(200))",
    )
    assert len(conditions) == 1
    assert "%-999" in params
    assert "%999" in params


def test_append_codigo_contains_builds_wildcard():
    conditions: list[str] = []
    params: list[str] = []
    append_codigo_fragment_conditions(
        conditions,
        params,
        fragment="796",
        match_mode="contains",
        code_col="CAST(Code AS NVARCHAR(200))",
    )
    assert params == ["%796%"]


def test_normalize_address_filter_strips_prefix_and_accents():
    assert normalize_address_filter("Calle Gran Vía") == "GRAN VIA"
    assert normalize_address_filter("Avenida Diagonal 100") == "DIAGONAL 100"


def test_looks_like_address_query():
    assert looks_like_address_query("Gran Vía 12, Madrid") is True
    assert looks_like_address_query("796-404") is False
    assert looks_like_address_query("999", has_prinex_code=True) is False


def test_parse_address_query_comma_and_en():
    assert parse_address_query("Gran Vía 12, Madrid") == ("Gran Vía 12", "Madrid", None)
    assert parse_address_query("Calle Mayor en Valladolid")[0] == "Calle Mayor"
    assert parse_address_query("Calle Mayor en Valladolid")[1] == "Valladolid"


def test_append_newmmt_address_conditions():
    conditions: list[str] = []
    params: list[str] = []
    assert append_newmmt_address_conditions(conditions, params, calle="Gran Vía") is True
    assert "Address" in conditions[0]
    assert "%GRAN VIA%" in params


def test_zona_lote_cp_cinco_digitos_es_igualdad():
    conditions: list[str] = []
    params: list[str] = []
    assert append_newmmt_zona_lote_conditions(conditions, params, provincia="", cp="46600", localidad="") is True
    assert "LIKE ?" not in conditions[0]
    assert params == ["46600"]


def test_zona_lote_cp_en_localidad_se_trata_como_cp():
    conditions: list[str] = []
    params: list[str] = []
    assert append_newmmt_zona_lote_conditions(conditions, params, provincia="", cp="", localidad="46600") is True
    assert params == ["46600"]
    assert all("Address" not in c for c in conditions)


def test_append_gdp_address_conditions():
    conditions: list[str] = []
    params: list[str] = []
    assert append_gdp_address_conditions(conditions, params, calle="Mayor") is True
    assert "NOMBRE_VIA" in conditions[0]
    assert "%MAYOR%" in params
