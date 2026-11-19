"""A2UI: catálogo cerrado y saneado de las pantallas que compone el agente."""
import json
from types import SimpleNamespace

import pytest

from app.services.a2ui import A2uiError, validate_surface
from app.services.workspace_tools import UI_BLOCK_KEY, execute_workspace_tool

FORM = [
    {"id": "root", "component": "Card", "child": "col"},
    {"id": "col", "component": "Column", "children": ["title", "name", "send"]},
    {"id": "title", "component": "Text", "text": "# Alta", "variant": "h2", "onclick": "alert(1)"},
    {"id": "name", "component": "TextField", "label": "Nombre", "value": {"@path": "/form/name"}},
    {"id": "send_label", "component": "Text", "text": "Enviar"},
    {"id": "send", "component": "Button", "child": "send_label",
     "action": {"event": {"name": "enviar", "context": {"nombre": {"@path": "/form/name"}}}}},
]


def test_valida_y_descarta_propiedades_fuera_de_catalogo():
    s = validate_surface(FORM, {"form": {"name": "Ana"}}, title="Alta")
    title = next(c for c in s["components"] if c["id"] == "title")
    assert "onclick" not in title and s["version"] == "1.0" and s["data"]["form"]["name"] == "Ana"


@pytest.mark.parametrize("bad, msg", [
    ([{"id": "x", "component": "Text", "text": "a"}], "root"),
    ([{"id": "root", "component": "Script", "src": "x"}], "catálogo"),
    ([{"id": "root", "component": "Card", "child": "nope"}], "inexistentes"),
    ([{"id": "root-1", "component": "Text", "text": "a"}], "id no válido"),
    ([{"id": "root", "component": "Image", "url": "javascript:alert(1)"}], "https"),
    ([{"id": "root", "component": "Button", "action": {"functionCall": {"@call": "openUrl"}}}], "event"),
    ([{"id": "root", "component": "Text", "text": {"@call": "x"}}], "@call"),
])
def test_rechaza_pantallas_peligrosas_o_rotas(bad, msg):
    with pytest.raises(A2uiError, match=msg):
        validate_surface(bad)


def test_tool_pantalla_devuelve_bloque_aparte():
    out = json.loads(execute_workspace_tool(None, "pantalla_mostrar", {"titulo": "Alta", "componentes": FORM},
                                            session=SimpleNamespace()))
    assert out["ok"] and out[UI_BLOCK_KEY]["type"] == "a2ui" and out[UI_BLOCK_KEY]["surface"]["title"] == "Alta"
    err = json.loads(execute_workspace_tool(None, "pantalla_mostrar", {"titulo": "x", "componentes": []},
                                            session=SimpleNamespace()))
    assert err["ok"] is False


def test_motor_saca_el_bloque_de_la_respuesta():
    from app.services.agent_chat_engine import _take_ui_block

    ctx = SimpleNamespace(ui_blocks=[])
    content = _take_ui_block(ctx, json.dumps({"ok": True, UI_BLOCK_KEY: {"type": "a2ui"}}))
    assert json.loads(content) == {"ok": True} and ctx.ui_blocks == [{"type": "a2ui"}]
