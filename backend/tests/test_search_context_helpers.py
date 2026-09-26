"""Tests del contexto de búsqueda acumulativo."""
from __future__ import annotations

from app.services.search_context_helpers import (
    format_search_ctx_for_prompt,
    infer_search_ctx_from_user_text,
    merge_search_ctx,
    search_ctx_from_tool_args,
)


def test_merge_search_ctx_accumulates_criteria():
    merged = merge_search_ctx(
        {"provincia": "Valladolid"},
        {"prefijo": "VI", "codigo_fragment": "999", "codigo_match": "contains"},
    )
    assert merged["provincia"] == "Valladolid"
    assert merged["prefijo"] == "VI"
    assert merged["codigo_fragment"] == "999"


def test_infer_suffix_from_user_text():
    inferred = infer_search_ctx_from_user_text("que acabe 999")
    assert inferred["codigo_fragment"] == "999"
    assert inferred["codigo_match"] == "suffix"


def test_search_ctx_from_tool_args():
    updates = search_ctx_from_tool_args(
        "search_activos",
        {"prefijo": "VI", "provincia": "VALLADOLID", "codigo_fragment": "999"},
    )
    assert updates == {
        "prefijo": "VI",
        "provincia": "VALLADOLID",
        "codigo_fragment": "999",
    }


def test_infer_provincia_from_user_text():
    inferred = infer_search_ctx_from_user_text("¿Hay activos en Valladolid?")
    assert inferred["provincia"] == "VALLADOLID"


def test_format_search_ctx_for_prompt():
    text = format_search_ctx_for_prompt({"prefijo": "VI", "provincia": "Valladolid"})
    assert "prefijo=VI" in text
    assert "provincia=Valladolid" in text
