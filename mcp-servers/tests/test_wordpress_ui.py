"""MCP Apps de WordPress: pantallas ui:// enlazadas a las tools y mesa editorial."""
import asyncio

from servers import wordpress_server as WP


def _tools():
    return {t.name: t for t in asyncio.run(WP.mcp.list_tools())}


def test_tools_declaran_su_pantalla():
    tools = _tools()
    assert tools["wp_mesa_editorial"].meta == {"ui": {"resourceUri": WP.UI_MESA}}
    assert tools["wp_leer_entrada"].meta == {"ui": {"resourceUri": WP.UI_ENTRADA}}
    assert tools["wp_actualizar_entrada"].meta is None


def test_recursos_ui_son_mcp_app():
    resources = {str(r.uri): r for r in asyncio.run(WP.mcp.list_resources())}
    for uri in (WP.UI_MESA, WP.UI_ENTRADA):
        assert resources[uri].mimeType == WP.MCP_APP_MIME
        contents = list(asyncio.run(WP.mcp.read_resource(uri)))
        html = contents[0].content
        assert "ui/initialize" in html and "tools/call" in html
        assert "<script src=" not in html  # autocontenida: sin recursos externos


def test_mesa_editorial_agrupa_por_estado():
    posts = [
        {"id": 1, "status": "draft", "title": {"rendered": "Uno"}, "modified": "2026-11-01"},
        {"id": 2, "status": "future", "title": {"rendered": "Dos &amp; tres"}},
        {"id": 3, "status": "draft", "title": {"rendered": "<b>Cuatro</b>"}},
    ]
    mesa = WP.mesa_editorial(posts)
    assert mesa["ok"] and mesa["total"] == 3
    assert [e["id"] for e in mesa["columnas"]["draft"]] == [1, 3]
    assert mesa["columnas"]["future"][0]["titulo"] == "Dos & tres"
    assert mesa["columnas"]["publish"] == []


def test_a_gutenberg_envuelve_html_plano():
    html = ('<h2>Equipo</h2>\n<p>Texto con <a href="/x">enlace</a>.</p>'
            '<ul><li>uno</li><li>dos</li></ul><ol><li>a</li></ol><h3>Más</h3>'
            '<img src="a.jpg" alt="pez"><table><tr><td>1</td></tr></table><div class="x">raro</div>')
    out = WP.a_gutenberg(html)
    assert out.startswith("<!-- wp:heading -->\n<h2>Equipo</h2>\n<!-- /wp:heading -->")
    assert '<!-- wp:paragraph -->\n<p>Texto con <a href="/x">enlace</a>.</p>' in out
    assert '<!-- wp:list {"ordered": true} -->\n<ol>' in out
    assert '<!-- wp:heading {"level": 3} -->' in out
    assert '<!-- wp:image -->\n<figure class="wp-block-image"><img src="a.jpg" alt="pez"></figure>' in out
    assert '<!-- wp:table -->\n<figure class="wp-block-table"><table>' in out
    assert '<!-- wp:html -->\n<div class="x">raro</div>' in out
    assert out.count("<!-- wp:") == out.count("<!-- /wp:") == 8


def test_a_gutenberg_respeta_bloques_existentes():
    ya = "<!-- wp:paragraph -->\n<p>x</p>\n<!-- /wp:paragraph -->"
    assert WP.a_gutenberg(ya) == ya
    assert WP.a_gutenberg("") == ""
