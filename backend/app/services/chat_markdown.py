"""Markdown acotado → HTML sanitizado para burbujas de chat.

El HTML se inyecta en el frontend con dangerouslySetInnerHTML y el texto
viene de un LLM que a su vez lee datos de cliente. Por eso:

1. Python-Markdown convierte el subconjunto acordado (negrita, cursiva,
   listas, tablas, código, saltos de línea).
2. nh3 recorta a una allowlist estricta de tags y cero atributos.
   La traza MCP se añade después. El post-proceso PII es opcional
   (Ajustes de plataforma; suelo de env off por defecto).

Por qué estas librerías:
- Python-Markdown cubre el subconjunto con extensiones de stdlib del
  propio paquete (tables, fenced_code, nl2br). No hace falta un plugin
  extra y es lo que los modelos suelen emitir.
- nh3 (ammonia/Rust) es el sanitizador que Django adoptó al retirar
  bleach. Bleach está en mantenimiento y no lo añadimos en paralelo.
"""
from __future__ import annotations

import html
import re

import markdown
import nh3

ALLOWED_TAGS: set[str] = {
    "p",
    "strong",
    "em",
    "ul",
    "ol",
    "li",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "code",
    "pre",
    "br",
    "h3",
    "h4",
}

# Cero atributos: sin href, src, style, class, on*.
# class="tool" (traza) y class="pii-mask" (si PII está activo) se inyectan después.
ALLOWED_ATTRIBUTES: dict[str, set[str]] = {}

_MD_EXTENSIONS = ["tables", "fenced_code", "sane_lists", "nl2br"]
_HEADING_OPEN_RE = re.compile(r"<h[12](\s[^>]*)?>", re.I)
_HEADING_CLOSE_RE = re.compile(r"</h[12]\s*>", re.I)
_TABLE_SEP_RE = re.compile(r"^\s*\|?[\s:|-]+\|\s*[\s:|-]+")


def _is_fence(line: str) -> bool:
    return line.lstrip().startswith("```")


def _is_table_sep(line: str) -> bool:
    return "|" in line and bool(_TABLE_SEP_RE.match(line))


def isolate_markdown_tables(text: str) -> str:
    """Separa tablas GFM en su propio bloque.

    Python-Markdown solo reconoce una tabla si el bloque empieza por la
    cabecera. Los modelos suelen escribir ``**Título**`` y la tabla en la
    línea siguiente, sin línea en blanco: el bloque se convierte en un
    ``<p>`` con pipes literales.
    """
    lines = str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[str] = []
    i = 0
    in_fence = False

    while i < len(lines):
        line = lines[i]
        if _is_fence(line):
            in_fence = not in_fence
            out.append(line)
            i += 1
            continue

        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if not in_fence and "|" in line and nxt and _is_table_sep(nxt):
            if out and out[-1].strip():
                out.append("")
            out.append(line)
            out.append(nxt)
            i += 2
            while i < len(lines) and "|" in lines[i] and not _is_table_sep(lines[i]) and not _is_fence(lines[i]):
                out.append(lines[i])
                i += 1
            if i < len(lines) and lines[i].strip():
                out.append("")
            continue

        out.append(line)
        i += 1

    return "\n".join(out)


def markdown_to_safe_html(text: str) -> str:
    """Convierte markdown de LLM a HTML seguro. Vacío → cadena vacía."""
    if not text or not str(text).strip():
        return ""
    raw = markdown.markdown(
        isolate_markdown_tables(str(text).strip()),
        extensions=_MD_EXTENSIONS,
        output_format="html",
    )
    # # / ## no están en la allowlist; los bajamos a h3 para no perder el título.
    raw = _HEADING_OPEN_RE.sub("<h3>", raw)
    raw = _HEADING_CLOSE_RE.sub("</h3>", raw)
    return nh3.clean(
        raw,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=set(),
        link_rel=None,
        strip_comments=True,
    )


def html_to_plain(content: str) -> str:
    """Aplana HTML de burbuja para reinyectarlo al modelo como texto.

    Conserva saltos de bloque y celdas de tabla para que el histórico
    de un turno con listas/tablas siga siendo legible.
    """
    if not content:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", content, flags=re.I)
    text = re.sub(r"</p\s*>", "\n", text, flags=re.I)
    text = re.sub(r"</h[1-6]\s*>", "\n", text, flags=re.I)
    text = re.sub(r"</li\s*>", "\n", text, flags=re.I)
    text = re.sub(r"</tr\s*>", "\n", text, flags=re.I)
    text = re.sub(r"</t[dh]\s*>", " | ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()
