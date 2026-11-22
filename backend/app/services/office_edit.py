"""Edición quirúrgica de artefactos Office (CWP10): lista de operaciones que se
aplican sobre el binario ACTUAL — conserva el formato que el usuario aplicó en
ONLYOFFICE, a diferencia de reescribir el documento entero con ``contenido``.

Cada op es ``{"op": <nombre>, ...parámetros}``; índices y posiciones son 1-based,
las referencias de celda/rango son las de Excel (``B2``, ``A1:D10``). Si una op
falla no se persiste nada (atómico).
"""
from __future__ import annotations

import io
import re
from typing import Any


def apply_office_ops(kind: str, blob: bytes, ops: list[dict[str, Any]]) -> tuple[bytes, list[str]]:
    if not isinstance(ops, list) or not ops:
        raise ValueError("operaciones debe ser una lista no vacía")
    if kind == "sheet":
        return _xlsx_ops(blob, ops)
    if kind == "document":
        return _docx_ops(blob, ops)
    if kind == "presentation":
        return _pptx_ops(blob, ops)
    raise ValueError(f"Tipo Office no soportado: {kind}")


def _hex(value: Any, default: str = "FFFF00") -> str:
    v = str(value or default).strip().lstrip("#")
    return ("FF" + v) if len(v) == 6 else v


def _col_idx(ref: Any) -> int:
    from openpyxl.utils import column_index_from_string

    if isinstance(ref, int):
        return ref
    return column_index_from_string(str(ref).strip().upper())


# ── xlsx ──────────────────────────────────────────────────────────────────


def _xlsx_ops(blob: bytes, ops: list[dict[str, Any]]) -> tuple[bytes, list[str]]:
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    wb = load_workbook(io.BytesIO(blob))
    done: list[str] = []
    for op in ops:
        o = str(op.get("op") or "")
        ws = wb[str(op["hoja"])] if op.get("hoja") else wb.active

        if o == "hoja_crear":
            wb.create_sheet(title=str(op.get("nombre") or f"Hoja{len(wb.sheetnames) + 1}"))
            done.append(f"hoja creada «{wb.sheetnames[-1]}»")
        elif o == "hoja_renombrar":
            viejo, ws.title = ws.title, str(op["nuevo"])
            done.append(f"hoja «{viejo}» → «{ws.title}»")
        elif o == "hoja_eliminar":
            if len(wb.sheetnames) < 2:
                raise ValueError("No se puede eliminar la única hoja")
            wb.remove(ws)
            done.append("hoja eliminada")
        elif o == "celda_valor":
            ws[str(op["celda"])] = op.get("valor")
            done.append(f"{op['celda']} ← {op.get('valor')}")
        elif o == "celdas_valores":
            from openpyxl.utils.cell import range_boundaries

            min_c, min_r, _, _ = range_boundaries(str(op["rango"]))
            for i, fila in enumerate(op["valores"]):
                for j, valor in enumerate(fila):
                    ws.cell(row=min_r + i, column=min_c + j, value=valor)
            done.append(f"{op['rango']} escrito")
        elif o == "celdas_limpiar":
            for row in ws[str(op["rango"])]:
                for c in row:
                    c.value = None
            done.append(f"{op['rango']} limpiado")
        elif o == "celdas_formato":
            fill = PatternFill(start_color=_hex(op.get("relleno") or op.get("fill")), end_color=_hex(op.get("relleno") or op.get("fill")), fill_type="solid") if (op.get("relleno") or op.get("fill")) else None
            font_kw: dict[str, Any] = {}
            if op.get("negrita") is not None:
                font_kw["bold"] = bool(op["negrita"])
            if op.get("cursiva") is not None:
                font_kw["italic"] = bool(op["cursiva"])
            if op.get("subrayado") is not None:
                font_kw["underline"] = "single" if op["subrayado"] else None
            if op.get("color"):
                font_kw["color"] = _hex(op["color"])
            if op.get("tam"):
                font_kw["size"] = float(op["tam"])
            align = Alignment(horizontal=str(op["alinear"])) if op.get("alinear") else None
            side = Side(style="thin")
            for row in ws[str(op["rango"])]:
                for c in row:
                    if fill:
                        c.fill = fill
                    if font_kw:
                        f = c.font
                        c.font = Font(name=f.name, size=font_kw.get("size", f.size), color=font_kw.get("color", f.color),
                                      bold=font_kw.get("bold", f.bold), italic=font_kw.get("italic", f.italic),
                                      underline=font_kw.get("underline", f.underline))
                    if align:
                        c.alignment = Alignment(horizontal=align.horizontal, vertical=c.alignment.vertical, wrap_text=c.alignment.wrap_text)
                    if op.get("formato_num"):
                        c.number_format = str(op["formato_num"])
                    if op.get("borde"):
                        c.border = Border(left=side, right=side, top=side, bottom=side)
            done.append(f"{op['rango']} formateado")
        elif o == "filas_insertar":
            ws.insert_rows(int(op["fila"]), int(op.get("n") or 1))
            done.append(f"{op.get('n') or 1} fila(s) en {op['fila']}")
        elif o == "filas_eliminar":
            ws.delete_rows(int(op["fila"]), int(op.get("n") or 1))
            done.append(f"{op.get('n') or 1} fila(s) borradas desde {op['fila']}")
        elif o == "columnas_insertar":
            ws.insert_cols(_col_idx(op["columna"]), int(op.get("n") or 1))
            done.append(f"columna(s) en {op['columna']}")
        elif o == "columnas_eliminar":
            ws.delete_cols(_col_idx(op["columna"]), int(op.get("n") or 1))
            done.append(f"columna(s) borradas desde {op['columna']}")
        elif o == "columna_ancho":
            ws.column_dimensions[str(op["columna"]).upper()].width = float(op["ancho"])
            done.append(f"ancho {op['columna']} = {op['ancho']}")
        elif o == "fila_alto":
            ws.row_dimensions[int(op["fila"])].height = float(op["alto"])
            done.append(f"alto fila {op['fila']} = {op['alto']}")
        elif o == "combinar":
            ws.merge_cells(str(op["rango"]))
            done.append(f"{op['rango']} combinado")
        elif o == "descombinar":
            ws.unmerge_cells(str(op["rango"]))
            done.append(f"{op['rango']} descombinado")
        elif o == "ordenar":
            from openpyxl.utils.cell import range_boundaries

            min_c, min_r, max_c, max_r = range_boundaries(str(op["rango"]))
            rows = [[ws.cell(row=r, column=c).value for c in range(min_c, max_c + 1)] for r in range(min_r, max_r + 1)]
            if not rows:
                raise ValueError("Rango vacío")
            ref = op.get("columna")
            if isinstance(ref, str) and not re.fullmatch(r"[A-Za-z]+", ref):
                ref = rows[0].index(ref) + 1 if ref in rows[0] else 1
            elif isinstance(ref, str):
                ref = _col_idx(ref) - min_c + 1
            idx = int(ref) - 1
            cab, datos = rows[0], rows[1:]
            datos.sort(key=lambda r: (r[idx] is None, r[idx]), reverse=bool(op.get("descendente")))
            for i, fila in enumerate([cab] + datos):
                for j, valor in enumerate(fila):
                    ws.cell(row=min_r + i, column=min_c + j, value=valor)
            done.append(f"{op['rango']} ordenado")
        elif o == "autofiltro":
            ws.auto_filter.ref = str(op["rango"])
            done.append(f"autofiltro en {op['rango']}")
        elif o == "congelar":
            ws.freeze_panes = str(op.get("celda") or "A2")
            done.append(f"congelado en {ws.freeze_panes}")
        else:
            raise ValueError(f"Op de Excel desconocida: {o}")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), done


# ── docx ──────────────────────────────────────────────────────────────────

_DOCX_ESTILOS = {
    "titulo": "Heading 1", "titulo1": "Heading 1", "titulo2": "Heading 2", "titulo3": "Heading 3",
    "titulo4": "Heading 4", "heading1": "Heading 1", "heading2": "Heading 2", "heading3": "Heading 3",
    "vineta": "List Bullet", "bullet": "List Bullet", "numero": "List Number", "number": "List Number",
    "normal": "Normal",
}


def _docx_paragraphs(doc) -> list:
    from docx.text.paragraph import Paragraph

    return [Paragraph(p, doc) for p in doc.element.body.iterchildren() if p.tag.endswith("}p")]


def _docx_runs_in(doc):
    for p in _docx_paragraphs(doc):
        yield from p.runs
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    yield from p.runs


def _apply_run_format(run, op: dict[str, Any]) -> None:
    if op.get("negrita") is not None:
        run.bold = bool(op["negrita"])
    if op.get("cursiva") is not None:
        run.italic = bool(op["cursiva"])
    if op.get("subrayado") is not None:
        run.underline = bool(op["subrayado"])
    if op.get("tam"):
        from docx.shared import Pt

        run.font.size = Pt(float(op["tam"]))
    if op.get("color"):
        from docx.shared import RGBColor

        run.font.color.rgb = RGBColor.from_string(str(op["color"]).lstrip("#"))
    if op.get("resaltado"):
        from docx.enum.text import WD_COLOR_INDEX

        colores = {"amarillo": WD_COLOR_INDEX.YELLOW, "verde": WD_COLOR_INDEX.BRIGHT_GREEN,
                   "rosa": WD_COLOR_INDEX.PINK, "azul": WD_COLOR_INDEX.TURQUOISE,
                   "rojo": WD_COLOR_INDEX.RED, "gris": WD_COLOR_INDEX.GRAY_25}
        run.font.highlight_color = colores.get(str(op["resaltado"]).lower(), WD_COLOR_INDEX.YELLOW)


def _docx_ops(blob: bytes, ops: list[dict[str, Any]]) -> tuple[bytes, list[str]]:
    from docx import Document

    doc = Document(io.BytesIO(blob))
    done: list[str] = []
    for op in ops:
        o = str(op.get("op") or "")
        if o == "parrafo_insertar":
            estilo = _DOCX_ESTILOS.get(str(op.get("estilo") or "normal").lower(), "Normal")
            pos = op.get("posicion")
            texto = str(op.get("texto") or "")
            if pos in (None, "final"):
                doc.add_paragraph(texto, style=estilo)
            else:
                paras = _docx_paragraphs(doc)
                idx = max(0, min(int(pos) - 1, len(paras)))
                nuevo = doc.add_paragraph(texto, style=estilo)
                paras[idx]._p.addprevious(nuevo._p)
            done.append("párrafo insertado")
        elif o == "titulo":
            doc.add_heading(str(op.get("texto") or ""), level=min(int(op.get("nivel") or 1), 4))
            done.append("título insertado")
        elif o == "buscar_reemplazar":
            buscar, reemplazar = str(op.get("buscar") or ""), str(op.get("reemplazar") or "")
            if not buscar:
                raise ValueError("buscar_reemplazar necesita «buscar»")
            n = 0
            for p in _docx_paragraphs(doc):
                if buscar in p.text and p.runs:
                    full = p.text.replace(buscar, reemplazar)
                    p.runs[0].text = full
                    for r in p.runs[1:]:
                        r.text = ""
                    n += 1
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for p in cell.paragraphs:
                            if buscar in p.text and p.runs:
                                p.runs[0].text = p.text.replace(buscar, reemplazar)
                                for r in p.runs[1:]:
                                    r.text = ""
                                n += 1
            done.append(f"{n} reemplazo(s)")
        elif o == "formato_texto":
            buscar = str(op.get("buscar") or "")
            if not buscar:
                raise ValueError("formato_texto necesita «buscar»")
            n = 0
            for run in _docx_runs_in(doc):
                if buscar in (run.text or ""):
                    _apply_run_format(run, op)
                    n += 1
            done.append(f"formato en {n} fragmento(s)")
        elif o == "tabla_insertar":
            filas = op.get("filas") or []
            if not filas:
                raise ValueError("tabla_insertar necesita «filas»")
            tabla = doc.add_table(rows=len(filas), cols=max(len(f) for f in filas))
            tabla.style = "Table Grid"
            for r, fila in enumerate(filas):
                for c, valor in enumerate(fila):
                    tabla.rows[r].cells[c].text = str(valor)
            done.append(f"tabla {len(filas)}×{len(filas[0])} insertada")
        elif o == "lista":
            items = op.get("items") or []
            estilo = "List Number" if op.get("numerada") else "List Bullet"
            for item in items:
                doc.add_paragraph(str(item), style=estilo)
            done.append(f"lista de {len(items)}")
        elif o == "salto_pagina":
            from docx.enum.text import WD_BREAK

            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            done.append("salto de página")
        else:
            raise ValueError(f"Op de Word desconocida: {o}")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue(), done


# ── pptx ──────────────────────────────────────────────────────────────────


def _pptx_slide(prs, idx: Any):
    n = int(idx)
    if n < 1 or n > len(prs.slides):
        raise ValueError(f"Diapositiva {n} fuera de rango (hay {len(prs.slides)})")
    return prs.slides[n - 1]


def _pptx_text_frames(slide):
    for shape in slide.shapes:
        if shape.has_text_frame:
            yield shape.text_frame
        if getattr(shape, "has_table", False):
            for row in shape.table.rows:
                for cell in row.cells:
                    yield cell.text_frame


def _pptx_ops(blob: bytes, ops: list[dict[str, Any]]) -> tuple[bytes, list[str]]:
    from pptx import Presentation
    from pptx.util import Pt

    prs = Presentation(io.BytesIO(blob))
    done: list[str] = []
    for op in ops:
        o = str(op.get("op") or "")
        if o == "diapositiva_nueva":
            slide = prs.slides.add_slide(prs.slide_layouts[1])
            if slide.shapes.title:
                slide.shapes.title.text = str(op.get("titulo") or "")
            body = next((ph for ph in slide.placeholders if ph.placeholder_format.idx == 1), None)
            items = op.get("bullets") or ([op["contenido"]] if op.get("contenido") else [])
            if body is not None:
                tf = body.text_frame
                tf.clear()
                for i, item in enumerate(items):
                    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                    p.text = str(item)
            done.append(f"diapositiva {len(prs.slides)} creada")
        elif o == "diapositiva_eliminar":
            n = int(op["indice"])
            xml_slides = list(prs.slides._sldIdLst)
            if n < 1 or n > len(xml_slides):
                raise ValueError(f"Diapositiva {n} fuera de rango (hay {len(xml_slides)})")
            prs.slides._sldIdLst.remove(xml_slides[n - 1])
            done.append("diapositiva eliminada")
        elif o == "diapositiva_titulo":
            slide = _pptx_slide(prs, op["indice"])
            if slide.shapes.title:
                slide.shapes.title.text = str(op.get("titulo") or "")
            done.append(f"título de {op['indice']}")
        elif o == "diapositiva_contenido":
            slide = _pptx_slide(prs, op["indice"])
            body = next((ph for ph in slide.placeholders if ph.placeholder_format.idx == 1), None)
            if body is None:
                raise ValueError("La diapositiva no tiene cuerpo de contenido")
            tf = body.text_frame
            tf.clear()
            items = op.get("lineas") or op.get("bullets") or []
            for i, item in enumerate(items):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = str(item)
            done.append(f"contenido de {op['indice']}")
        elif o == "texto_reemplazar":
            buscar, reemplazar = str(op.get("buscar") or ""), str(op.get("reemplazar") or "")
            if not buscar:
                raise ValueError("texto_reemplazar necesita «buscar»")
            n = 0
            for slide in prs.slides:
                for tf in _pptx_text_frames(slide):
                    for p in tf.paragraphs:
                        for r in p.runs:
                            if buscar in (r.text or ""):
                                r.text = r.text.replace(buscar, reemplazar)
                                n += 1
            done.append(f"{n} reemplazo(s)")
        elif o == "formato_texto":
            buscar = str(op.get("buscar") or "")
            if not buscar:
                raise ValueError("formato_texto necesita «buscar»")
            slides = [_pptx_slide(prs, op["indice"])] if op.get("indice") else list(prs.slides)
            n = 0
            for slide in slides:
                for tf in _pptx_text_frames(slide):
                    for p in tf.paragraphs:
                        for r in p.runs:
                            if buscar in (r.text or ""):
                                if op.get("negrita") is not None:
                                    r.font.bold = bool(op["negrita"])
                                if op.get("cursiva") is not None:
                                    r.font.italic = bool(op["cursiva"])
                                if op.get("tam"):
                                    r.font.size = Pt(float(op["tam"]))
                                if op.get("color"):
                                    from pptx.dml.color import RGBColor

                                    r.font.color.rgb = RGBColor.from_string(str(op["color"]).lstrip("#"))
                                n += 1
            done.append(f"formato en {n} fragmento(s)")
        elif o == "notas":
            slide = _pptx_slide(prs, op["indice"])
            slide.notes_slide.notes_text_frame.text = str(op.get("texto") or "")
            done.append(f"notas de {op['indice']}")
        else:
            raise ValueError(f"Op de PowerPoint desconocida: {o}")
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue(), done
