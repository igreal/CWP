"""Texto ↔ binario Office (CWP10): el agente escribe contenido legible y el
servidor genera el docx/xlsx/pptx real del artefacto; al leer, el binario se
extrae de vuelta a texto para que el agente vea lo que el usuario editó.

- ``document`` (docx): markdown acotado — títulos (#…####), párrafos, listas
  (-, 1.), tablas pipe y negrita/cursiva en línea.
- ``sheet`` (xlsx): CSV — primera fila = cabecera en negrita.
- ``presentation`` (pptx): markdown — ``---`` separa diapositivas; ``#`` título,
  ``##`` subtítulo, ``-`` bullets, el resto cuerpo de texto.
"""
from __future__ import annotations

import csv
import io
import re
from typing import Any


_OFFICE_WRITE_KINDS = {"document", "sheet", "presentation"}
_BOLD_ITALIC = re.compile(r"(\*\*.+?\*\*|\*[^*\n]+?\*)")


def build_office_bytes(kind: str, text: str) -> bytes:
    if kind == "document":
        return _docx(text)
    if kind == "sheet":
        return _xlsx(text)
    if kind == "presentation":
        return _pptx(text)
    raise ValueError(f"Tipo Office no soportado: {kind}")


# ── docx ──────────────────────────────────────────────────────────────────


def _add_runs(paragraph, text: str) -> None:
    for chunk in _BOLD_ITALIC.split(text):
        if not chunk:
            continue
        if chunk.startswith("**") and chunk.endswith("**"):
            paragraph.add_run(chunk[2:-2]).bold = True
        elif chunk.startswith("*") and chunk.endswith("*"):
            paragraph.add_run(chunk[1:-1]).italic = True
        else:
            paragraph.add_run(chunk)


def _is_table_row(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and s.endswith("|") and s.count("|") >= 2


def _table_cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_sep_row(line: str) -> bool:
    return _is_table_row(line) and all(set(c) <= set(":- ") for c in _table_cells(line))


def _docx(text: str) -> bytes:
    from docx import Document

    doc = Document()
    lines = (text or "").replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if _is_table_row(s):
            rows = []
            while i < len(lines) and _is_table_row(lines[i].strip()):
                if not _is_sep_row(lines[i].strip()):
                    rows.append(_table_cells(lines[i]))
                i += 1
            if rows:
                table = doc.add_table(rows=len(rows), cols=max(len(r) for r in rows))
                table.style = "Table Grid"
                for r, cells in enumerate(rows):
                    for c, cell in enumerate(cells):
                        para = table.rows[r].cells[c].paragraphs[0]
                        _add_runs(para, cell)
                        if r == 0:
                            for run in para.runs:
                                run.bold = True
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            doc.add_heading(m.group(2), level=min(len(m.group(1)), 4))
            i += 1
            continue
        if re.match(r"^[-*•]\s+", s):
            p = doc.add_paragraph(style="List Bullet")
            _add_runs(p, re.sub(r"^[-*•]\s+", "", s))
            i += 1
            continue
        if re.match(r"^\d+[.)]\s+", s):
            p = doc.add_paragraph(style="List Number")
            _add_runs(p, re.sub(r"^\d+[.)]\s+", "", s))
            i += 1
            continue
        p = doc.add_paragraph()
        _add_runs(p, s)
        i += 1
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ── xlsx ──────────────────────────────────────────────────────────────────


def _xlsx(text: str) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    raw = (text or "").strip()
    dialect = csv.excel
    try:
        dialect = csv.Sniffer().sniff(raw[:2000], delimiters=",;\t")
    except csv.Error:
        pass
    rows = [r for r in csv.reader(io.StringIO(raw), dialect) if any(str(c).strip() for c in r)]
    wb = Workbook()
    ws = wb.active
    ws.title = "Datos"
    for r, cells in enumerate(rows):
        for c, value in enumerate(cells):
            cell = ws.cell(row=r + 1, column=c + 1, value=_typed(str(value).strip()))
            if r == 0:
                cell.font = Font(bold=True)
    for col in ws.columns:
        width = max((len(str(c.value)) for c in col if c.value is not None), default=8)
        ws.column_dimensions[col[0].column_letter].width = min(max(width + 2, 10), 60)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _typed(value: str) -> Any:
    if not value:
        return value
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value.replace(",", "."))
    except ValueError:
        return value


# ── pptx ──────────────────────────────────────────────────────────────────


def _pptx(text: str) -> bytes:
    from pptx import Presentation
    from pptx.util import Inches, Pt

    prs = Presentation()
    slides = re.split(r"(?m)^\s*---\s*$", text or "")
    for raw in slides:
        raw = raw.strip()
        if not raw:
            continue
        title, subtitle, bullets, body = "", "", [], []
        for line in raw.split("\n"):
            s = line.strip()
            if s.startswith("# "):
                title = s[2:].strip()
            elif s.startswith("## "):
                subtitle = s[3:].strip()
            elif re.match(r"^[-*•]\s+", s):
                bullets.append(re.sub(r"^[-*•]\s+", "", s))
            elif s:
                body.append(s)
        layout = prs.slide_layouts[1] if (bullets or body) else prs.slide_layouts[5]
        slide = prs.slides.add_slide(layout)
        if slide.shapes.title:
            slide.shapes.title.text = title or subtitle or " "
        body_shape = None
        for ph in slide.placeholders:
            if ph.placeholder_format.idx == 1:
                body_shape = ph
                break
        if body_shape is not None:
            tf = body_shape.text_frame
            tf.clear()
            items = [(b, 0, True) for b in bullets] + [(b, 0, False) for b in body]
            if subtitle:
                items = [(subtitle, 0, False)] + items
            for idx, (txt, _lvl, is_bullet) in enumerate(items):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                p.text = ("• " if is_bullet else "") + txt
                p.font.size = Pt(20 if is_bullet else 16)
        elif (bullets or body or subtitle):
            box = slide.shapes.add_textbox(Inches(0.6), Inches(1.5), Inches(8.5), Inches(5))
            tf = box.text_frame
            for idx, txt in enumerate([subtitle] + ["• " + b for b in bullets] + body):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                p.text = txt
    if not prs.slides:
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        if slide.shapes.title:
            slide.shapes.title.text = "Sin contenido"
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


# ── binario → texto (el agente lee lo que el usuario editó) ───────────────


MAX_OFFICE_TEXT_CHARS = 300_000


def extract_office_text(kind: str, blob: bytes) -> str:
    if kind == "document":
        text = _docx_text(blob)
    elif kind == "sheet":
        text = _xlsx_text(blob)
    elif kind == "presentation":
        text = _pptx_text(blob)
    else:
        raise ValueError(f"Tipo Office no soportado: {kind}")
    if len(text) > MAX_OFFICE_TEXT_CHARS:
        text = text[:MAX_OFFICE_TEXT_CHARS] + "\n… (contenido recortado)"
    return text


def _docx_text(blob: bytes) -> str:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(io.BytesIO(blob))
    out: list[str] = []
    for child in doc.element.body.iterchildren():
        if child.tag.endswith("}p"):
            p = Paragraph(child, doc)
            text = p.text.strip()
            if not text:
                continue
            style = (p.style.name if p.style is not None else "") or ""
            if style.startswith("Heading") and style.split()[-1].isdigit():
                out.append("#" * min(int(style.split()[-1]), 4) + " " + text)
            elif style.startswith(("List Bullet", "List Number")):
                out.append("- " + text)
            else:
                out.append(text)
        elif child.tag.endswith("}tbl"):
            for row in Table(child, doc).rows:
                cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                out.append("| " + " | ".join(cells) + " |")
    return "\n\n".join(out)


def _xlsx_text(blob: bytes) -> str:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(blob), data_only=True)
    blocks: list[str] = []
    for ws in wb.worksheets:
        buf = io.StringIO()
        w = csv.writer(buf)
        for row in ws.iter_rows(values_only=True):
            vals = ["" if v is None else str(v) for v in row]
            while vals and not vals[-1].strip():
                vals.pop()
            if any(v.strip() for v in vals):
                w.writerow(vals)
        block = buf.getvalue().strip()
        if len(wb.worksheets) > 1:
            block = f"--- hoja: {ws.title} ---\n{block}" if block else f"--- hoja: {ws.title} ---"
        if block:
            blocks.append(block)
    return "\n\n".join(blocks)


def _pptx_text(blob: bytes) -> str:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(blob))
    slides: list[str] = []
    for slide in prs.slides:
        lines: list[str] = []
        title_shape = slide.shapes.title
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            text = shape.text_frame.text.strip()
            if not text:
                continue
            if shape is title_shape or (title_shape is not None and shape == title_shape):
                lines.append("# " + text.split("\n")[0].strip())
            else:
                lines.extend("- " + ln.strip() for ln in text.split("\n") if ln.strip())
        if lines:
            slides.append("\n".join(lines))
    return "\n\n---\n\n".join(slides)
