"""Los marcadores que publicamos como formato no pueden llegar como argumento."""
from __future__ import annotations

import json
from types import SimpleNamespace

from app.services.published_examples import (
    EXAMPLE_CODE_FORMAT,
    EXAMPLE_CODE_PREFIX,
    markers_in_value,
    published_examples_args_error,
    published_examples_error,
)


def test_markers_in_value_rejects_published_examples():
    assert markers_in_value(EXAMPLE_CODE_FORMAT) == [EXAMPLE_CODE_FORMAT]
    assert markers_in_value(EXAMPLE_CODE_PREFIX) == [EXAMPLE_CODE_PREFIX]
    assert markers_in_value({"desde": "paso:19", "columna": EXAMPLE_CODE_FORMAT}) == []
    assert markers_in_value("CH-000-042-043-722") == []
    assert markers_in_value("CH-1") == []
    assert markers_in_value(f"CH-000-042-043-722,{EXAMPLE_CODE_FORMAT}") == [EXAMPLE_CODE_FORMAT]


def test_published_examples_error_names_the_marker():
    msg = published_examples_error([EXAMPLE_CODE_FORMAT])
    assert EXAMPLE_CODE_FORMAT in msg
    assert "ejemplo" in msg
    assert "paso:" in msg


def test_published_examples_args_error_names_param_and_marker():
    err = published_examples_args_error({"codigos_inmueble": EXAMPLE_CODE_FORMAT})
    assert err is not None
    assert "codigos_inmueble" in err
    assert EXAMPLE_CODE_FORMAT in err
    assert published_examples_args_error({"codigos_inmueble": "CH-000-042-043-722"}) is None
    assert published_examples_args_error({"codigos_inmueble": EXAMPLE_CODE_PREFIX}) is not None


def test_execute_tool_rejects_published_marker_without_mcp(monkeypatch):
    from app.services import mcp_client
    from app.services.agent_chat_engine import _execute_tool

    tool = SimpleNamespace(name="datos_basicos_inmueble", input_schema=None, description="x")
    tool.governance = "read"
    server = SimpleNamespace(slug="sareb", tools=[tool])

    def _fail(*_args, **_kwargs):
        raise AssertionError("no se debe llamar al MCP con un marcador publicado")

    monkeypatch.setattr(mcp_client, "call_mcp_tool", _fail)
    content, _label, denied = _execute_tool(
        "datos_basicos_inmueble",
        {"codigos_inmueble": EXAMPLE_CODE_FORMAT},
        {"datos_basicos_inmueble": server},
    )
    assert denied is False
    payload = json.loads(content)
    assert payload["ok"] is False
    assert EXAMPLE_CODE_FORMAT in payload["error"]
    assert "ejemplo" in payload["error"]

    content_short, _label, _denied = _execute_tool(
        "datos_basicos_inmueble",
        {"codigos_inmueble": EXAMPLE_CODE_PREFIX},
        {"datos_basicos_inmueble": server},
    )
    payload_short = json.loads(content_short)
    assert payload_short["ok"] is False
    assert f"«{EXAMPLE_CODE_PREFIX}»" in payload_short["error"]
