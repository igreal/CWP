"""Schemas OpenAI: overrides de catálogo intactos; tools nuevas usan input_schema del discover."""
from __future__ import annotations

import json
from types import SimpleNamespace

from app.services.llm.tool_schema_builder import (
    coerce_tool_args,
    empty_required_string_args,
    required_args_error,
    tool_parameters,
    tool_to_openai_schema,
)


def _tool(name: str, input_schema: dict | None = None):
    return SimpleNamespace(name=name, input_schema=input_schema, description=name)


def test_search_activos_keeps_catalog_override():
    schema = tool_parameters(_tool("search_activos", {"type": "object", "properties": {"foo": {"type": "string"}}}))
    assert "provincia" in schema["properties"]
    assert "foo" not in schema["properties"]


def test_unknown_tool_uses_discovered_schema():
    discovered = {
        "type": "object",
        "properties": {"expediente": {"type": "string"}},
        "required": ["expediente"],
    }
    schema = tool_parameters(_tool("listar_foo", discovered))
    assert schema["properties"] == discovered["properties"]
    assert "codigo_prinex" not in schema["properties"]


def test_unknown_tool_without_schema_keeps_legacy_prinex():
    schema = tool_parameters(_tool("get_posesion"))
    assert "codigo_prinex" in schema["properties"]


def test_empty_required_string_args_detects_blank_identifier():
    tool = _tool("datos_basicos_inmueble")
    assert empty_required_string_args(tool, {"codigos_inmueble": ""}) == ["codigos_inmueble"]
    assert empty_required_string_args(tool, {"codigos_inmueble": "   "}) == ["codigos_inmueble"]
    assert empty_required_string_args(tool, {"codigos_inmueble": "CH-1"}) == []
    assert empty_required_string_args(tool, {}) == ["codigos_inmueble"]
    assert required_args_error(tool, {}) == "codigos_inmueble es obligatorio"
    assert required_args_error(tool, {"codigos_inmueble": ""}) == (
        "codigos_inmueble es obligatorio y no puede estar vacío"
    )
    search = _tool("search_activos")
    assert empty_required_string_args(search, {"codigo_fragment": ""}) == []
    assert required_args_error(_tool("excel_escribir"), {}) == "nombre es obligatorio"


def test_execute_tool_rejects_empty_required_without_mcp(monkeypatch):
    from app.services import mcp_client
    from app.services.agent_chat_engine import _execute_tool

    tool = _tool("datos_basicos_inmueble")
    tool.governance = "read"
    server = SimpleNamespace(slug="sareb", tools=[tool])

    def _fail(*_args, **_kwargs):
        raise AssertionError("no se debe llamar al MCP con identificador vacío")

    monkeypatch.setattr(mcp_client, "call_mcp_tool", _fail)
    content, _label, denied = _execute_tool(
        "datos_basicos_inmueble",
        {"codigos_inmueble": ""},
        {"datos_basicos_inmueble": server},
    )
    assert denied is False
    payload = json.loads(content)
    assert payload["ok"] is False
    assert "vacío" in payload["error"]


def test_execute_tool_rejects_missing_required_without_mcp(monkeypatch):
    from app.services import mcp_client
    from app.services.agent_chat_engine import _execute_tool

    tool = _tool("excel_escribir")
    tool.governance = "write"
    server = SimpleNamespace(slug="utils", tools=[tool])

    def _fail(*_args, **_kwargs):
        raise AssertionError("no se debe llamar al MCP con un obligatorio ausente")

    monkeypatch.setattr(mcp_client, "call_mcp_tool", _fail)
    content, _label, denied = _execute_tool("excel_escribir", {}, {"excel_escribir": server})
    assert denied is False
    payload = json.loads(content)
    assert payload["ok"] is False
    assert payload["error"] == "nombre es obligatorio"
    assert "Field required" not in payload["error"]
    assert "validation error" not in payload["error"].lower()


def test_sareb_tools_require_id_lists_not_prinex():
    bucket = tool_parameters(_tool("query_bucket_vays"))
    assert "ids_sareb" in bucket["properties"]
    assert "ids_sareb" in bucket["required"]
    assert "codigo_prinex" not in bucket["properties"]
    ficha = tool_parameters(_tool("datos_basicos_inmueble"))
    assert "codigos_inmueble" in ficha["properties"]
    assert "codigos_inmueble" in ficha["required"]
    assert "codigo_prinex" not in ficha["properties"]


def test_excel_escribir_hides_binary_channel():
    schema = tool_parameters(_tool("excel_escribir"))
    assert "nombre" in schema["properties"]
    assert "hojas_json" in schema["properties"]
    assert "hojas_ref" in schema["properties"]
    assert "plantilla_file_id" in schema["properties"]
    assert "content_base64" not in schema["properties"]
    assert "hojas_payload" not in schema["properties"]
    assert "plantilla_base64" not in schema["properties"]
    assert "nombre" in schema["required"]
    assert "hojas_json" not in schema["required"]
    assert "hojas_ref" not in schema["required"]
    assert "plantilla_file_id" not in schema["required"]


def test_excel_rango_exposes_raw_range():
    schema = tool_parameters(_tool("excel_rango"))
    assert "desde" in schema["properties"]
    assert "hasta" in schema["properties"]
    assert "hoja" in schema["properties"]
    assert "fila_cabecera" not in schema["properties"]
    assert "file_id" in schema["required"]
    assert "desde" not in schema["required"]


def test_excel_metadatos_is_read_schema():
    schema = tool_parameters(_tool("excel_metadatos"))
    assert schema["properties"] == {
        "file_id": {"type": "string", "description": "file_id del Excel en el contexto del ciclo."},
    }
    assert schema["required"] == ["file_id"]


def test_openai_schema_allows_paso_ref_on_string_args():
    schema = tool_to_openai_schema(_tool("datos_basicos_inmueble", None))
    param = schema["function"]["parameters"]["properties"]["codigos_inmueble"]
    assert "anyOf" in param
    kinds = {branch.get("type") for branch in param["anyOf"]}
    assert kinds == {"string", "object"}
    obj = next(branch for branch in param["anyOf"] if branch.get("type") == "object")
    assert obj["required"] == ["desde", "columna"]
    dumped = json.dumps(schema, ensure_ascii=False)
    assert "SAREB" not in dumped
    assert "VAyS" not in dumped
    assert "CODIGO_INMUEBLE" not in dumped


def test_coerce_tool_args_stringifies_numeric_cp():
    tool = _tool(
        "resumen_ocupacion_zona",
        {
            "type": "object",
            "properties": {
                "cp": {"type": "string"},
                "localidad": {"type": "string"},
                "limite": {"type": "integer"},
            },
        },
    )
    out = coerce_tool_args(tool, {"cp": 46600, "limite": "50"})
    assert out["cp"] == "46600"
    assert out["limite"] == 50


def test_execute_tool_stringifies_numeric_cp_before_mcp(monkeypatch):
    from app.core.config import settings
    from app.services import agent_chat_engine
    from app.services.agent_chat_engine import _execute_tool

    tool = _tool(
        "resumen_ocupacion_zona",
        {"type": "object", "properties": {"cp": {"type": "string"}, "limite": {"type": "integer"}}},
    )
    tool.governance = "read"
    server = SimpleNamespace(slug="ocupacion", tools=[tool])
    captured: dict = {}

    def _capture(_server, _name, arguments):
        captured.update(arguments)
        return {"ok": True, "data": {}}

    monkeypatch.setattr(settings, "MCP_LIVE_ENABLED", True)
    # Sin caché: un resultado cacheado en Redis por otra ejecución saltaría la llamada.
    monkeypatch.setattr(settings, "MCP_TOOL_CACHE_ENABLED", False)
    monkeypatch.setattr(agent_chat_engine, "call_mcp_tool", _capture)
    content, _label, denied = _execute_tool(
        "resumen_ocupacion_zona",
        {"cp": 46600, "limite": 50},
        {"resumen_ocupacion_zona": server},
    )
    assert denied is False
    assert json.loads(content)["ok"] is True
    assert captured["cp"] == "46600"
    assert captured["limite"] == 50


def test_openai_schema_keeps_cell_desde_as_literal():
    schema = tool_to_openai_schema(_tool("excel_rango", None))
    hoja = schema["function"]["parameters"]["properties"]["hoja"]
    assert "anyOf" in hoja
    desde = schema["function"]["parameters"]["properties"]["desde"]
    assert desde.get("type") == "string"
    assert "anyOf" not in desde
