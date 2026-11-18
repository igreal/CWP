"""Limpieza determinista de una tabla (CSV o xlsx) sin pasar las filas por el modelo.

Tres reglas, aplicadas en este orden y contadas por separado:

1. ``quitar_vacias``: fuera la fila si alguna de esas columnas está vacía.
2. ``conservar_columna`` + ``conservar_valores``: fuera la fila si su valor
   no está en la lista (la lista suele llegar por referencia a otro paso).
3. ``quitar_si_contiene``: fuera la fila si la columna contiene alguno de los
   textos (comparación literal, sensible a mayúsculas).

Las columnas se nombran por su cabecera. No hay vocabulario de negocio: la
skill decide qué columnas y qué valores. La herramienta devuelve recuentos,
nunca el contenido de las filas.
"""
from __future__ import annotations

import csv
import io
import json
from typing import Any

from openpyxl import Workbook, load_workbook

from shared.excel_utils import XLSX_MIME, resolve_hoja_name

CSV_MIME = "text/csv"
_CSV_ENCODINGS = ("utf-8-sig", "cp1252", "latin-1")
_SIN_FILAS_CAP = 50


def _key(value: Any) -> str:
    """312661, 312661.0 y ' 312661 ' son el mismo valor. El resto, texto sin extremos."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _as_list(raw: Any, campo: str) -> list[str]:
    if raw is None or raw == "" or raw == []:
        return []
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    text = str(raw).strip()
    if text.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{campo} no es una lista JSON válida") from exc
        if not isinstance(parsed, list):
            raise ValueError(f"{campo} debe ser una lista")
        return [str(x).strip() for x in parsed if str(x).strip()]
    return [part.strip() for part in text.split(",") if part.strip()]


def _as_contiene(raw: Any) -> dict[str, list[str]]:
    if raw is None or raw == "" or raw == {}:
        return {}
    parsed = raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("quitar_si_contiene_json debe ser un objeto JSON {columna: [textos]}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("quitar_si_contiene_json debe ser un objeto {columna: [textos]}")
    out: dict[str, list[str]] = {}
    for col, textos in parsed.items():
        items = textos if isinstance(textos, list) else [textos]
        vals = [str(t) for t in items if str(t) != ""]
        if not vals:
            raise ValueError(f"quitar_si_contiene: «{col}» no tiene textos")
        out[str(col)] = vals
    return out


def _is_xlsx(content: bytes, nombre: str) -> bool:
    if nombre.lower().endswith((".xlsx", ".xlsm")):
        return True
    if nombre.lower().endswith((".csv", ".txt")):
        return False
    return content[:2] == b"PK"


def _decode_csv(content: bytes) -> tuple[str, str]:
    for enc in _CSV_ENCODINGS:
        try:
            return content.decode(enc), enc
        except UnicodeDecodeError:
            continue
    raise ValueError("No se pudo decodificar el CSV")


def _sniff_delimiter(text: str) -> str:
    sample = "\n".join(text.splitlines()[:20])
    try:
        return csv.Sniffer().sniff(sample, delimiters=";,\t|").delimiter
    except csv.Error:
        first = text.splitlines()[0] if text else ""
        return ";" if first.count(";") >= first.count(",") else ","


def _line_terminator(text: str) -> str:
    return "\r\n" if "\r\n" in text[:4096] else "\n"


def _column_indexes(header: list[Any], names: list[str], campo: str) -> dict[str, int]:
    labels = [_key(h) for h in header]
    index: dict[str, int] = {}
    for i, label in enumerate(labels):
        if label:
            index.setdefault(label, i)
    missing = [n for n in names if n not in index]
    if missing:
        disponibles = ", ".join(label for label in labels if label) or "(ninguna)"
        raise ValueError(
            f"{campo}: columna no presente en la cabecera: {', '.join(missing)}. "
            f"Columnas disponibles: {disponibles}. Si la cabecera no está en la fila indicada, ajusta cabecera_fila."
        )
    return {n: index[n] for n in names}


def _cell(row: list[Any], i: int) -> Any:
    return row[i] if i < len(row) else None


def clean_rows(
    header: list[Any],
    rows: list[list[Any]],
    *,
    quitar_vacias: list[str],
    conservar_columna: str,
    conservar_valores: list[str],
    quitar_si_contiene: dict[str, list[str]],
) -> tuple[list[list[Any]], dict[str, Any]]:
    """Aplica las tres reglas. Devuelve filas conservadas y recuentos."""
    if conservar_columna and not conservar_valores:
        raise ValueError(
            "conservar_valores está vacío: con conservar_columna se eliminarían todas las filas. "
            "Pasa la lista (o la referencia al paso que la tiene)."
        )
    if conservar_valores and not conservar_columna:
        raise ValueError("conservar_valores necesita conservar_columna")
    cols = list(quitar_vacias)
    if conservar_columna:
        cols.append(conservar_columna)
    cols.extend(quitar_si_contiene)
    idx = _column_indexes(header, list(dict.fromkeys(cols)), "tabla_limpiar")

    permitidos = {_key(v) for v in conservar_valores if _key(v)}
    vistos: set[str] = set()
    por_regla = {"vacias": {c: 0 for c in quitar_vacias}, "fuera_de_lista": 0, "contiene": {c: 0 for c in quitar_si_contiene}}
    kept: list[list[Any]] = []
    filas_en_blanco = 0
    for row in rows:
        if all(_key(v) == "" for v in row):
            filas_en_blanco += 1
            continue
        motivo = None
        for col in quitar_vacias:
            if _key(_cell(row, idx[col])) == "":
                motivo = ("vacias", col)
                break
        if motivo is None and conservar_columna:
            val = _key(_cell(row, idx[conservar_columna]))
            if val not in permitidos:
                motivo = ("fuera_de_lista", None)
            else:
                vistos.add(val)
        if motivo is None:
            for col, textos in quitar_si_contiene.items():
                raw = _cell(row, idx[col])
                text = "" if raw is None else str(raw)
                if any(t in text for t in textos):
                    motivo = ("contiene", col)
                    break
        if motivo is None:
            kept.append(row)
        elif motivo[0] == "fuera_de_lista":
            por_regla["fuera_de_lista"] += 1
        else:
            por_regla[motivo[0]][motivo[1]] += 1

    sin_filas = sorted(permitidos - vistos) if conservar_columna else []
    stats = {
        "filas_entrada": len(rows),
        "filas_en_blanco": filas_en_blanco,
        "eliminadas": por_regla,
        "filas_salida": len(kept),
        "valores_lista": len(permitidos),
        "valores_sin_filas_n": len(sin_filas),
        "valores_sin_filas": sin_filas[:_SIN_FILAS_CAP],
    }
    return kept, stats


def clean_table(
    content: bytes,
    *,
    nombre: str,
    hoja: Any = "",
    cabecera_fila: int = 1,
    quitar_vacias: Any = "",
    conservar_columna: str = "",
    conservar_valores: Any = "",
    quitar_si_contiene: Any = "",
) -> tuple[bytes, str, dict[str, Any]]:
    """Limpia la tabla y devuelve (contenido, content_type, recuentos) en el mismo formato de entrada."""
    if not content:
        raise ValueError("Fichero vacío")
    head_n = int(cabecera_fila or 1)
    if head_n < 1:
        raise ValueError("cabecera_fila debe ser ≥ 1")
    vacias = _as_list(quitar_vacias, "quitar_vacias")
    valores = _as_list(conservar_valores, "conservar_valores")
    contiene = _as_contiene(quitar_si_contiene)
    col_keep = (conservar_columna or "").strip()
    if not (vacias or col_keep or contiene):
        raise ValueError("tabla_limpiar necesita al menos una regla")

    if _is_xlsx(content, nombre):
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            sheet = resolve_hoja_name(hoja, list(wb.sheetnames))
            ws = wb[sheet]
            all_rows = [list(r) for r in ws.iter_rows(values_only=True)]
            others = {n: [list(r) for r in wb[n].iter_rows(values_only=True)] for n in wb.sheetnames if n != sheet}
            order = list(wb.sheetnames)
        finally:
            wb.close()
        if len(all_rows) < head_n:
            raise ValueError(f"La hoja «{sheet}» no llega a la fila {head_n}")
        top, header, body = all_rows[: head_n - 1], all_rows[head_n - 1], all_rows[head_n:]
        kept, stats = clean_rows(
            header, body,
            quitar_vacias=vacias, conservar_columna=col_keep,
            conservar_valores=valores, quitar_si_contiene=contiene,
        )
        out = Workbook()
        out.remove(out.active)
        for name in order:
            ws_out = out.create_sheet(title=name)
            rows_out = (top + [header] + kept) if name == sheet else others[name]
            for r in rows_out:
                ws_out.append(r)
        buf = io.BytesIO()
        out.save(buf)
        stats.update({"formato": "xlsx", "hoja": sheet, "cabecera_fila": head_n})
        return buf.getvalue(), XLSX_MIME, stats

    text, encoding = _decode_csv(content)
    delimiter = _sniff_delimiter(text)
    terminator = _line_terminator(text)
    all_rows = [list(r) for r in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)]
    if len(all_rows) < head_n:
        raise ValueError(f"El CSV no llega a la fila {head_n}")
    top, header, body = all_rows[: head_n - 1], all_rows[head_n - 1], all_rows[head_n:]
    kept, stats = clean_rows(
        header, body,
        quitar_vacias=vacias, conservar_columna=col_keep,
        conservar_valores=valores, quitar_si_contiene=contiene,
    )
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, delimiter=delimiter, lineterminator=terminator)
    for r in top + [header] + kept:
        writer.writerow(r)
    out_enc = "utf-8-sig" if encoding == "utf-8-sig" and content[:3] == b"\xef\xbb\xbf" else (
        "utf-8" if encoding == "utf-8-sig" else encoding
    )
    stats.update({
        "formato": "csv",
        "separador": delimiter,
        "codificacion": out_enc,
        "cabecera_fila": head_n,
    })
    return buf.getvalue().encode(out_enc), CSV_MIME, stats
