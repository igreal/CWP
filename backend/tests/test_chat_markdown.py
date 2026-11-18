"""Markdown acotado → HTML sanitizado (allowlist) y aplanado para el histórico."""
from app.services.chat_markdown import html_to_plain, markdown_to_safe_html


def test_bold_becomes_strong():
    html = markdown_to_safe_html("hola **x** adiós")
    assert "<strong>x</strong>" in html
    assert "**x**" not in html


def test_italic_and_inline_code():
    html = markdown_to_safe_html("un *énfasis* y `codigo`")
    assert "<em>" in html
    assert "<code>" in html
    assert "codigo" in html


def test_table_emits_table_tags():
    md = "| A | B |\n| --- | --- |\n| 1 | 2 |"
    html = markdown_to_safe_html(md)
    assert "<table>" in html
    assert "<th>" in html
    assert "<td>" in html


def test_table_after_bold_title_without_blank_line():
    md = (
        "**Usuarios y actividad**\n"
        "| Métrica | Actual | Anterior | Variación |\n"
        "|---|---|---|---|\n"
        "| Shares de captura | 235 | 66 | +256.1% |\n"
        "| Feed (impresiones) | 146,647 | 95,319 | +53.8% |"
    )
    html = markdown_to_safe_html(md)
    assert "<table>" in html
    assert "<th>" in html
    assert "Shares de captura" in html
    assert "|---|" not in html
    assert "<strong>Usuarios y actividad</strong>" in html


def test_table_inside_fence_stays_code():
    md = "```\n| A | B |\n|---|---|\n| 1 | 2 |\n```"
    html = markdown_to_safe_html(md)
    assert "<table>" not in html
    assert "<pre>" in html
    assert "|" in html


def test_script_does_not_survive():
    html = markdown_to_safe_html('antes <script>alert(1)</script> después')
    low = html.lower()
    assert "<script" not in low
    assert "alert(1)" not in html


def test_img_onerror_does_not_survive():
    html = markdown_to_safe_html('<img src=x onerror="alert(1)">')
    low = html.lower()
    assert "<img" not in low
    assert "onerror" not in low


def test_javascript_href_does_not_survive():
    html = markdown_to_safe_html('<a href="javascript:alert(1)">pincha</a>')
    low = html.lower()
    assert "<a" not in low
    assert "javascript:" not in low
    assert "href=" not in low


def test_markdown_link_does_not_emit_anchor():
    html = markdown_to_safe_html("[pincha](javascript:alert(1))")
    low = html.lower()
    assert "<a" not in low
    assert "javascript:" not in low
    assert "pincha" in html


def test_no_attributes_on_allowed_tags():
    html = markdown_to_safe_html('<p class="x" onclick="alert(1)" style="color:red">ok</p>')
    assert "class=" not in html
    assert "onclick" not in html.lower()
    assert "style=" not in html
    assert "ok" in html


def test_html_to_plain_keeps_table_and_list_structure():
    html = (
        "<p>Resumen</p>"
        "<ul><li>uno</li><li>dos</li></ul>"
        "<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table>"
    )
    plain = html_to_plain(html)
    assert "Resumen" in plain
    assert "uno" in plain
    assert "dos" in plain
    assert "A" in plain and "B" in plain
    assert "1" in plain and "2" in plain


def test_empty_input():
    assert markdown_to_safe_html("") == ""
    assert markdown_to_safe_html("   ") == ""
    assert html_to_plain("") == ""
