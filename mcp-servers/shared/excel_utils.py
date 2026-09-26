"""Excel genérico del MCP utils: metadatos, rango, validar, escribir.

La lectura entrega celdas literales. No hay cabecera, ni recuento de
registros, ni interpretación del contenido: eso lo hace el modelo.
``workbook_metadata`` da la forma del libro (ultima_fila) sin devolver
celdas; ``read_range`` vuelca un rango A1 y dice siempre qué se devolvió
de verdad. El techo es por celdas (``MAX_CELDAS_POR_LECTURA``), no por
filas: una pestaña de 454 columnas no cabe en el mismo presupuesto que
una de 3. El límite sigue el criterio de haris-musa/excel-mcp-server
(no se adopta el paquete).
"""
from __future__ import annotations

import io
import re
import unicodedata
from copy import copy
from datetime import date, datetime, time
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.cell import column_index_from_string, coordinate_from_string

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

MAX_CELDAS_POR_LECTURA = 4000

# Tope del fichero escrito, no del canal del modelo. Un libro con 63 filas × 400
# columnas cabe de sobra; el recorte avisa, no inventa filas.
MAX_CELDAS_POR_FICHERO = 250_000

_A1_CELL = re.compile(r"^[A-Za-z]+\d+$")

# Presets estructurales. Sin nombres de columna de un ciclo concreto:
# las columnas las pasa quien valida (columnas_json) o el propio encabezado.
TEMPLATES: dict[str, dict[str, Any]] = {
    "perimetro": {"hojas_min": 1},
    "tres_pestanas": {
        "hojas_min": 3,
        "cabecera_fila": 5,
        "filas_vacias": [3, 4],
        "exige_encabezado": True,
    },
    "tubo": {"hojas_min": 1, "cabecera_fila": 1},
    "stock": {
        "hojas_min": 1,
        "cabecera_fila": 5,
        "filas_vacias": [3, 4],
        "exige_encabezado": True,
    },
}


def _dimension_a1(filas: int, columnas: int) -> str:
    if filas <= 0 or columnas <= 0:
        return ""
    return f"A1:{get_column_letter(columnas)}{filas}"


def _a1(col: int, row: int) -> str:
    return f"{get_column_letter(col)}{row}"


def _parse_a1(ref: str) -> tuple[int, int]:
    """Notación A1 → (fila, columna) 1-based."""
    token = (ref or "").strip()
    if not token or not _A1_CELL.match(token):
        raise ValueError(f"Celda A1 no válida: {ref!r}")
    col_letter, row = coordinate_from_string(token.upper())
    return int(row), column_index_from_string(col_letter)


def _sheet_shape(ws: Any) -> tuple[int, int, str]:
    """Dimensión declarada por el xlsx. No recorre celdas."""
    filas = int(ws.max_row or 0)
    cols = int(ws.max_column or 0)
    dim = str(getattr(ws, "dimensions", None) or "").strip()
    if not dim:
        dim = _dimension_a1(filas, cols)
    return filas, cols, dim


def _probe_shape(ws: Any) -> tuple[int, int, str]:
    """Fallback si el xlsx no trae dimensión: cuenta sin conservar valores."""
    filas = 0
    cols = 0
    for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
        filas = i
        filled = 0
        for j, cell in enumerate(row, start=1):
            if cell is not None and str(cell).strip() != "":
                filled = j
        if filled > cols:
            cols = filled
    return filas, cols, _dimension_a1(filas, cols)


def _serialize_cell(value: Any) -> Any:
    """Celda vacía → None. Fechas ISO. Números y texto sin convertir a str."""
    if value is None:
        return None
    if isinstance(value, str):
        return None if value == "" else value
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.isoformat()
        if value.time() == time.min:
            return value.date().isoformat()
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.isoformat()
    return value


def workbook_metadata(content: bytes) -> dict[str, Any]:
    """Forma del libro: hojas, ultima_fila, ultima_columna, dimensión. Sin datos."""
    if not content:
        raise ValueError("Excel vacío")
    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        names = list(wb.sheetnames)
        hojas = []
        for name in names:
            ws = wb[name]
            filas, cols, dim = _sheet_shape(ws)
            if filas == 0 and cols == 0:
                filas, cols, dim = _probe_shape(ws)
            hojas.append({
                "nombre": name,
                "ultima_fila": filas,
                "ultima_columna": cols,
                "dimension": dim,
            })
        return {"ok": True, "hojas": hojas, "hojas_n": len(names), "nombres": names}
    finally:
        wb.close()


def _truncation_aviso(devuelto: str, pedido: str, siguiente: str) -> str:
    return f"devuelto {devuelto} de {pedido}; continúa en {siguiente}"


def resolve_hoja_name(hoja: Any, sheet_names: list[str]) -> str:
    """Nombre de hoja: vacío o 0 = primera; entero = índice 0-based; texto = nombre."""
    if not sheet_names:
        raise ValueError("El libro no tiene hojas")
    if hoja is None or hoja == "":
        return sheet_names[0]
    if isinstance(hoja, bool):
        raise ValueError("hoja no puede ser booleano")
    if isinstance(hoja, int):
        idx = hoja
    elif isinstance(hoja, str):
        text = hoja.strip()
        if not text:
            return sheet_names[0]
        if text.isdigit():
            idx = int(text)
        elif text in sheet_names:
            return text
        else:
            raise ValueError(f"Hoja «{text}» no existe. Hojas: {', '.join(sheet_names)}")
    else:
        text = str(hoja).strip()
        if not text:
            return sheet_names[0]
        if text.isdigit():
            idx = int(text)
        elif text in sheet_names:
            return text
        else:
            raise ValueError(f"Hoja «{text}» no existe. Hojas: {', '.join(sheet_names)}")
    if idx < 0 or idx >= len(sheet_names):
        raise ValueError(
            f"Índice de hoja {idx} fuera de rango (0-{len(sheet_names) - 1})"
        )
    return sheet_names[idx]


def read_range(
    content: bytes,
    *,
    hoja: str | int = "",
    desde: str = "A1",
    hasta: str = "",
) -> dict[str, Any]:
    """Vuelca celdas literales de un rango A1. Sin cabecera ni interpretación.

    ``hoja`` vacía = la primera. ``hasta`` vacío = final de la hoja.
    Si el rango no cabe en ``MAX_CELDAS_POR_LECTURA``, se recorta por filas:
    ``rango`` es lo realmente devuelto y ``aviso`` indica por dónde seguir.
    """
    if not content:
        raise ValueError("Excel vacío")
    start_row, start_col = _parse_a1(desde or "A1")
    hasta_ref = (hasta or "").strip()
    end_row: int | None
    end_col: int | None
    if hasta_ref:
        end_row, end_col = _parse_a1(hasta_ref)
    else:
        end_row = end_col = None

    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        names = list(wb.sheetnames)
        sheet_name = resolve_hoja_name(hoja, names)
        ws = wb[sheet_name]
        ultima_fila, ultima_columna, _dim = _sheet_shape(ws)
        probed = False
        if ultima_fila == 0 and ultima_columna == 0:
            ultima_fila, ultima_columna, _dim = _probe_shape(ws)
            probed = True

        if end_row is None:
            end_row = ultima_fila
        if end_col is None:
            end_col = ultima_columna

        empty = {
            "ok": True,
            "hoja": sheet_name,
            "rango": "",
            "celdas": [],
            "filas_devueltas": 0,
            "ultima_fila": ultima_fila,
            "ultima_columna": ultima_columna,
            "truncado": False,
            "aviso": None,
        }
        if ultima_fila <= 0 or ultima_columna <= 0 or end_row < start_row or end_col < start_col:
            return empty

        pedido = f"{_a1(start_col, start_row)}:{_a1(end_col, end_row)}"
        n_cols = end_col - start_col + 1
        filas_pedidas = end_row - start_row + 1
        filas_presupuesto = MAX_CELDAS_POR_LECTURA // n_cols if n_cols else 0
        filas_devueltas = min(filas_pedidas, filas_presupuesto)
        truncado = filas_devueltas < filas_pedidas
        if filas_devueltas <= 0:
            empty["truncado"] = truncado
            if truncado:
                empty["aviso"] = _truncation_aviso("", pedido, _a1(start_col, start_row))
            return empty

        actual_end_row = start_row + filas_devueltas - 1
        if probed:
            wb.close()
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            ws = wb[sheet_name]

        celdas: list[list[Any]] = []
        for row in ws.iter_rows(
            min_row=start_row,
            max_row=actual_end_row,
            min_col=start_col,
            max_col=end_col,
            values_only=True,
        ):
            celdas.append([_serialize_cell(c) for c in row])

        rango = f"{_a1(start_col, start_row)}:{_a1(end_col, actual_end_row)}"
        aviso = (
            _truncation_aviso(rango, pedido, _a1(start_col, actual_end_row + 1))
            if truncado
            else None
        )
        return {
            "ok": True,
            "hoja": sheet_name,
            "rango": rango,
            "celdas": celdas,
            "filas_devueltas": len(celdas),
            "ultima_fila": ultima_fila,
            "ultima_columna": ultima_columna,
            "truncado": truncado,
            "aviso": aviso,
        }
    finally:
        wb.close()


def _as_cabecera_fila(raw: Any) -> int | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, str) and raw.strip().isdigit():
        raw = int(raw.strip())
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError("cabecera_fila debe ser un entero ≥ 1")
    row_n = int(raw)
    if row_n < 1 or raw != row_n:
        raise ValueError("cabecera_fila debe ser un entero ≥ 1")
    return row_n


def _as_filas_vacias(raw: Any) -> list[int]:
    if raw is None or raw == "" or raw == []:
        return []
    if not isinstance(raw, (list, tuple)):
        raise ValueError("filas_vacias debe ser una lista de enteros")
    out: list[int] = []
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise ValueError("filas_vacias debe ser una lista de enteros ≥ 1")
        row_n = int(item)
        if row_n < 1 or item != row_n:
            raise ValueError("filas_vacias debe ser una lista de enteros ≥ 1")
        if row_n not in out:
            out.append(row_n)
    return out


_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_FORMATO_FECHA_MAX = 64


def _as_formato_fecha(raw: Any) -> str | None:
    """Formato Excel opt-in (p. ej. DD/MM/YYYY). Vacío = no convertir ni pintar fechas."""
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool) or isinstance(raw, (list, dict)):
        raise ValueError("formato_fecha debe ser un texto de formato Excel (p. ej. DD/MM/YYYY)")
    text = str(raw).strip()
    if not text:
        return None
    if len(text) > _FORMATO_FECHA_MAX:
        raise ValueError("formato_fecha es demasiado largo")
    return text


def _iso_date_back(value: Any) -> Any:
    """YYYY-MM-DD → fecha de Excel. Solo se usa si la hoja pide formato_fecha."""
    if isinstance(value, str) and _ISO_DATE.match(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return value
    return value


def _encabezado_cells(row: Any, *, formato_fecha: str | None) -> list[Any]:
    if isinstance(row, dict):
        cells = list(row.values())
    elif isinstance(row, (list, tuple)):
        cells = list(row)
    else:
        cells = [row]
    if not formato_fecha:
        return cells
    return [_iso_date_back(v) for v in cells]


def apply_sheet_layout(
    filas: list[Any],
    *,
    cabecera_fila: int | None = None,
    encabezado: list[Any] | None = None,
    formato_fecha: str | None = None,
) -> list[Any]:
    """Coloca un bloque superior y rellena filas vacías para que la tabla empiece en ``cabecera_fila``.

    Sirve para un bloque de 4 filas + cabecera en la 5, para cabecera en A1, o
    para cualquier otro desplazamiento mañana. Sin ambos argumentos, no toca las filas.
    ``formato_fecha`` es opt-in: sin él, las cadenas ISO del encabezado se quedan en texto.
    """
    header_at = _as_cabecera_fila(cabecera_fila)
    prefix_src = list(encabezado or [])
    if header_at is None and not prefix_src:
        return list(filas)
    if header_at is None:
        header_at = len(prefix_src) + 1
    fmt = _as_formato_fecha(formato_fecha)
    prefix: list[Any] = [_encabezado_cells(row, formato_fecha=fmt) for row in prefix_src]
    if len(prefix) > header_at - 1:
        raise ValueError(
            f"el encabezado tiene {len(prefix)} filas; no caben antes de la cabecera "
            f"(fila {header_at})"
        )
    while len(prefix) < header_at - 1:
        prefix.append([])
    return prefix + list(filas)


def assert_columnas_conservan_derivadas(
    columnas: list[str] | None,
    derivadas: list[dict[str, Any]] | None,
) -> None:
    """«columnas» es la proyección que se escribe. Si omites una derivada, no sale."""
    if not columnas or not derivadas:
        return
    wanted = {str(c).strip() for c in columnas if str(c).strip()}
    missing = [
        str(item.get("nombre") or "").strip()
        for item in derivadas
        if str(item.get("nombre") or "").strip() not in wanted
    ]
    missing = [name for name in missing if name]
    if missing:
        raise ValueError(
            "columnas no incluye las derivadas «"
            + ", ".join(missing)
            + "». Orden: filtro → cruzar → derivadas → columnas. "
            "«columnas» es lo que se escribe; incluye los nombres derivados, "
            "no solo las columnas de origen."
        )


def _sheet_row(content: bytes, sheet_name: str, row_n: int, last_col: int) -> list[Any]:
    page = read_range(
        content,
        hoja=sheet_name,
        desde=f"A{row_n}",
        hasta=f"{get_column_letter(last_col)}{row_n}",
    )
    return page["celdas"][0] if page["celdas"] else []


def _row_has_value(row: list[Any]) -> bool:
    return any(c is not None and str(c).strip() for c in row)


def validate_workbook(
    content: bytes,
    *,
    plantilla: str = "",
    hojas_min: int | None = None,
    columnas_requeridas: list[str] | None = None,
    cabecera_fila: int | None = None,
    filas_vacias: list[int] | None = None,
    columnas_exactas: bool = False,
) -> dict[str, Any]:
    spec = dict(TEMPLATES.get((plantilla or "").strip().lower()) or {})
    if hojas_min is not None:
        spec["hojas_min"] = hojas_min
    if columnas_requeridas is not None:
        spec["columnas_requeridas"] = columnas_requeridas
    if cabecera_fila is not None:
        spec["cabecera_fila"] = cabecera_fila
    if filas_vacias is not None:
        spec["filas_vacias"] = filas_vacias
    meta = workbook_metadata(content)
    errors: list[str] = []
    min_sheets = int(spec.get("hojas_min") or 1)
    if meta["hojas_n"] < min_sheets:
        errors.append(f"Se esperaban al menos {min_sheets} hojas; hay {meta['hojas_n']}")
    header_row = _as_cabecera_fila(spec.get("cabecera_fila"))
    empty_rows = _as_filas_vacias(spec.get("filas_vacias"))
    require_top = bool(spec.get("exige_encabezado"))
    for sheet in meta["hojas"]:
        last_col = max(1, int(sheet.get("ultima_columna") or 1))
        name = sheet["nombre"]
        if header_row:
            row = _sheet_row(content, name, header_row, last_col)
            if not _row_has_value(row):
                errors.append(f"«{name}»: la cabecera debe estar en la fila {header_row}")
        if require_top and header_row and header_row > 1:
            top = _sheet_row(content, name, 1, last_col)
            if not _row_has_value(top):
                errors.append(f"«{name}»: falta el bloque superior (fila 1 vacía)")
        for empty_n in empty_rows:
            if header_row and empty_n >= header_row:
                continue
            row = _sheet_row(content, name, empty_n, last_col)
            if _row_has_value(row):
                errors.append(f"«{name}»: la fila {empty_n} debe estar vacía")
    required = [str(c).strip() for c in (spec.get("columnas_requeridas") or []) if str(c).strip()]
    if required:
        first = meta["hojas"][0] if meta["hojas"] else None
        header_at = header_row or 1
        have: list[str] = []
        if first:
            last_col = max(1, int(first.get("ultima_columna") or 1))
            row = _sheet_row(content, first["nombre"], header_at, last_col)
            have = [str(c).strip() for c in row if c is not None and str(c).strip()]
        have_l = {c.lower() for c in have}
        missing = [c for c in required if c.strip().lower() not in have_l]
        if missing:
            errors.append("Faltan columnas: " + ", ".join(missing))
        elif columnas_exactas and [c.lower() for c in have] != [c.strip().lower() for c in required]:
            errors.append(
                "La cabecera no coincide en orden con las columnas exigidas: "
                + ", ".join(required)
            )
    hint = _aviso_plantilla_equivocada((plantilla or "").strip().lower(), meta, errors)
    if hint:
        errors.append(hint)
    return {
        "ok": not errors,
        "errores": errors,
        "plantilla": (plantilla or "").strip().lower() or None,
        "hojas_n": meta["hojas_n"],
        "nombres": meta["nombres"],
    }


def _aviso_plantilla_equivocada(
    plantilla: str, meta: dict[str, Any], errors: list[str]
) -> str | None:
    """Si el libro no encaja con el preset (varias hojas / cabecera no en fila 1), dilo."""
    if plantilla != "tubo" or not errors:
        return None
    hojas_n = int(meta.get("hojas_n") or 0)
    cabecera_no_en_1 = any("fila 1" in err for err in errors)
    if hojas_n < 3 and not cabecera_no_en_1:
        return None
    return (
        "Este libro tiene varias hojas o la cabecera no está en fila 1. "
        "La plantilla tubo exige un fichero de una hoja con cabecera en fila 1. "
        "Valida el file_id que devolvió excel_escribir del tubo, no el de otro libro del ciclo."
    )


def extract_filas(payload: Any) -> list[Any] | None:
    """Filas tabulares de un resultado de tool. None si el payload no trae tabla."""
    if not isinstance(payload, dict):
        return None
    inner = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    if not isinstance(inner, dict):
        return None
    for key in ("filas", "celdas", "rows"):
        val = inner.get(key)
        if isinstance(val, list):
            return val
    return None


def project_filas(filas: list[Any], columnas: list[str] | None = None) -> list[list[Any]]:
    """Normaliza a [cabecera, ...filas]. Sin ``columnas``, todas en el orden del resultado."""
    wanted = [str(c).strip() for c in (columnas or []) if str(c).strip()]
    if not filas:
        return [wanted] if wanted else []

    if all(isinstance(row, dict) for row in filas):
        keys = list(filas[0].keys())
        for row in filas[1:]:
            for key in row:
                if key not in keys:
                    keys.append(key)
        headers = wanted or [str(k) for k in keys]
        lookup = {str(k): k for k in keys}
        missing = [h for h in headers if h not in lookup]
        if missing:
            raise ValueError(
                "columnas no presentes en el resultado: "
                + ", ".join(missing)
                + ". Si no están en este paso, tráelas con cruzar o créalas con derivadas"
            )
        return [headers] + [[row.get(lookup[h]) for h in headers] for row in filas]

    matrix = [list(row) if isinstance(row, (list, tuple)) else [row] for row in filas]
    if not wanted:
        return matrix
    header = [str(c) if c is not None else "" for c in (matrix[0] if matrix else [])]
    index: dict[str, int] = {}
    for i, name in enumerate(header):
        index.setdefault(name, i)
    missing = [c for c in wanted if c not in index]
    if missing:
        raise ValueError(
            "columnas no presentes en el resultado: "
            + ", ".join(missing)
            + ". Si no están en este paso, tráelas con cruzar o créalas con derivadas"
        )
    return [[row[index[c]] if index[c] < len(row) else None for c in wanted] for row in matrix]


def _first_index(header: list[str]) -> dict[str, int]:
    """Nombre → posición. Con cabeceras repetidas manda la primera (la de la izquierda)."""
    index: dict[str, int] = {}
    for i, name in enumerate(header):
        index.setdefault(name, i)
    return index


def _cell_text(value: Any) -> str:
    """Texto tal cual para comparar. None es celda vacía. Sin strip ni minúsculas."""
    if value is None:
        return ""
    return str(value)


def parse_filtro(filtro: Any) -> dict[str, list[str]] | None:
    """Normaliza el filtro de hojas_ref. None/{} = sin filtro. No es un lenguaje de consulta."""
    if filtro is None or filtro == "" or filtro == {}:
        return None
    if not isinstance(filtro, dict):
        raise ValueError("filtro debe ser un objeto {columna: valor o [valores]}")
    parsed: dict[str, list[str]] = {}
    for key, raw in filtro.items():
        name = str(key)
        if not name:
            raise ValueError("filtro: hay una clave vacía")
        if isinstance(raw, (list, tuple)):
            parsed[name] = [_cell_text(item) for item in raw]
        else:
            parsed[name] = [_cell_text(raw)]
    return parsed or None


def data_row_count(filas: list[Any]) -> int:
    """Filas de datos. En matriz [cabecera, ...] no cuenta la cabecera."""
    if not filas:
        return 0
    if all(isinstance(row, dict) for row in filas):
        return len(filas)
    return max(0, len(filas) - 1)


def _filtro_column_names(filas: list[Any]) -> set[str] | None:
    if not filas:
        return None
    if all(isinstance(row, dict) for row in filas):
        keys: list[Any] = list(filas[0].keys())
        for row in filas[1:]:
            for key in row:
                if key not in keys:
                    keys.append(key)
        return {str(k) for k in keys}
    header = filas[0]
    if isinstance(header, dict):
        return {str(k) for k in header}
    if isinstance(header, (list, tuple)):
        return {str(c) if c is not None else "" for c in header}
    return {str(header)}


def _require_filtro_columns(filas: list[Any], parsed: dict[str, list[str]]) -> None:
    names = _filtro_column_names(filas)
    if names is None:
        missing = list(parsed)
    else:
        missing = [col for col in parsed if col not in names]
    if missing:
        raise ValueError("filtro: columna no presente en el resultado: " + ", ".join(missing))


def _row_matches(values: dict[str, Any], parsed: dict[str, list[str]]) -> bool:
    for col, allowed in parsed.items():
        if _cell_text(values.get(col)) not in allowed:
            return False
    return True


def filter_filas(filas: list[Any], filtro: Any) -> list[Any]:
    """Recorta filas por igualdad exacta de texto. AND entre claves, OR en listas.

    La clave es el nombre de columna del resultado. Si no existe, error explícito.
    No normaliza, no interpreta tipos más allá de comparar el texto.
    """
    parsed = parse_filtro(filtro)
    if parsed is None:
        return list(filas)
    _require_filtro_columns(filas, parsed)

    if all(isinstance(row, dict) for row in filas):
        lookup = {str(k): k for row in filas for k in row}
        kept = []
        for row in filas:
            values = {col: row.get(lookup[col]) for col in parsed}
            if _row_matches(values, parsed):
                kept.append(row)
        return kept

    matrix = [list(row) if isinstance(row, (list, tuple)) else [row] for row in filas]
    header = [str(c) if c is not None else "" for c in (matrix[0] if matrix else [])]
    index = _first_index(header)
    kept: list[Any] = [filas[0]]
    for original, row in zip(filas[1:], matrix[1:]):
        values = {col: row[index[col]] if index[col] < len(row) else None for col in parsed}
        if _row_matches(values, parsed):
            kept.append(original)
    return kept


AVAILABLE_COLUMNS_CAP = 20
_FILTER_VALUE_CAP = 6

_DERIVADA_KEYS = frozenset({"nombre", "de", "separar", "parte", "constante", "mapa"})
_MAPA_SAMPLE_CAP = 6


def result_column_names(filas: list[Any]) -> list[str]:
    """Nombres de columna en el orden del resultado. Vacío si no hay tabla."""
    if not filas:
        return []
    if all(isinstance(row, dict) for row in filas):
        keys: list[Any] = list(filas[0].keys())
        for row in filas[1:]:
            for key in row:
                if key not in keys:
                    keys.append(key)
        return [str(k) for k in keys]
    header = filas[0]
    if isinstance(header, dict):
        return [str(k) for k in header]
    if isinstance(header, (list, tuple)):
        return [str(c) if c is not None else "" for c in header]
    return [str(header)]


def available_columns_hint(filas: list[Any], *, cap: int = AVAILABLE_COLUMNS_CAP) -> str:
    names = [name for name in result_column_names(filas) if name]
    if not names:
        return ""
    shown = names[:cap]
    extra = len(names) - len(shown)
    tail = f" (+{extra})" if extra else ""
    return "columnas disponibles: " + ", ".join(shown) + tail


def _column_value_sample(filas: list[Any], col: str, *, cap: int = _FILTER_VALUE_CAP) -> str:
    """Valores distintos de una columna, para explicar un filtro que dejó 0 filas."""
    if not filas:
        return "(ninguno)"
    seen: list[str] = []
    extra = 0
    if all(isinstance(row, dict) for row in filas):
        lookup = {str(k): k for row in filas for k in row}
        key = lookup.get(col)
        rows = filas
        def _val(row: Any) -> Any:
            return row.get(key) if key is not None else None
    else:
        header = [str(c) if c is not None else "" for c in (filas[0] if isinstance(filas[0], (list, tuple)) else [])]
        idx = header.index(col) if col in header else -1
        rows = filas[1:]
        def _val(row: Any) -> Any:
            if not isinstance(row, (list, tuple)) or idx < 0 or idx >= len(row):
                return None
            return row[idx]
    known: set[str] = set()
    for row in rows:
        text = _cell_text(_val(row))
        if text in known:
            continue
        known.add(text)
        if len(seen) < cap:
            seen.append(text)
        else:
            extra += 1
    if not seen:
        return "(ninguno)"
    shown = ", ".join(repr(v) for v in seen)
    return f"{shown} (+{extra})" if extra else shown


def empty_filter_error(filas_antes: list[Any], filtro: Any, n_in: int) -> str:
    """El filtro recortó N→0: no es «falta la columna», es el literal."""
    parsed = parse_filtro(filtro) or {}
    bits = [
        f"{col} pedido {wanted} · en el paso: {_column_value_sample(filas_antes, col)}"
        for col, wanted in parsed.items()
    ]
    detalle = "; ".join(bits) if bits else "filtro vacío"
    return (
        f"el filtro no dejó filas ({n_in} de entrada, 0 de salida). "
        f"Comparación exacta de texto. {detalle}. "
        f"Quita el filtro o usa el literal tal cual aparece en el paso."
    )


def assert_filtro_dejo_filas(filas_antes: list[Any], filas_despues: list[Any], filtro: Any) -> None:
    n_in = data_row_count(filas_antes)
    n_out = data_row_count(filas_despues)
    if n_in > 0 and n_out == 0 and parse_filtro(filtro) is not None:
        raise ValueError(empty_filter_error(filas_antes, filtro, n_in))


def _missing_columns_error(missing: list[str], filas: list[Any], *, prefix: str) -> str:
    msg = f"{prefix}: {', '.join(missing)}"
    hint = available_columns_hint(filas)
    return f"{msg}. {hint}" if hint else msg


def parse_derivadas(derivadas: Any) -> list[dict[str, Any]] | None:
    """Normaliza derivadas de hojas_ref. None/[] = sin derivadas. Tres formas, ni una más."""
    if derivadas is None or derivadas == "" or derivadas == []:
        return None
    if not isinstance(derivadas, list):
        raise ValueError("derivadas debe ser una lista")
    parsed: list[dict[str, Any]] = []
    for i, item in enumerate(derivadas):
        if not isinstance(item, dict):
            raise ValueError(f"derivadas[{i}] debe ser un objeto")
        extra = [str(k) for k in item if k not in _DERIVADA_KEYS]
        if extra:
            raise ValueError(
                f"derivadas[{i}]: claves no soportadas ({', '.join(extra)}). "
                "Solo {nombre, de}, {nombre, de, separar, parte}, {nombre, de, mapa} o {nombre, constante}"
            )
        nombre = str(item.get("nombre") or "").strip()
        if not nombre:
            raise ValueError(f"derivadas[{i}] no tiene «nombre»")
        has_de = "de" in item
        has_sep = "separar" in item
        has_parte = "parte" in item
        has_const = "constante" in item
        has_mapa = "mapa" in item
        if has_const:
            if has_de or has_sep or has_parte or has_mapa:
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): constante no se combina con de/separar/parte/mapa"
                )
            parsed.append({"nombre": nombre, "constante": item.get("constante")})
            continue
        if not has_de:
            raise ValueError(
                f"derivadas[{i}] ({nombre}): falta «de» o «constante»"
            )
        fuente = str(item.get("de") or "").strip()
        if not fuente:
            raise ValueError(f"derivadas[{i}] ({nombre}): «de» está vacío")
        if has_mapa:
            if has_sep or has_parte:
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): mapa no se combina con separar/parte"
                )
            parsed.append({"nombre": nombre, "de": fuente, "mapa": _parse_mapa(item.get("mapa"), i, nombre)})
            continue
        if has_sep or has_parte:
            if not has_sep or not has_parte:
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): separar y parte van juntos"
                )
            sep = item.get("separar")
            if not isinstance(sep, str) or sep == "":
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): separar debe ser un texto no vacío"
                )
            raw_parte = item.get("parte")
            if isinstance(raw_parte, bool) or not isinstance(raw_parte, int):
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): parte debe ser un entero ≥ 1"
                )
            if raw_parte < 1:
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): parte es 1-based y debe ser ≥ 1"
                )
            parsed.append({
                "nombre": nombre,
                "de": fuente,
                "separar": sep,
                "parte": raw_parte,
            })
            continue
        parsed.append({"nombre": nombre, "de": fuente})
    return parsed or None


def _mapa_key(value: Any) -> str:
    """Clave de comparación del mapa: texto con los espacios de los extremos fuera."""
    return _cell_text(value).strip()


def _parse_mapa(raw: Any, i: int, nombre: str) -> dict[str, Any]:
    if not isinstance(raw, dict) or not raw:
        raise ValueError(
            f"derivadas[{i}] ({nombre}): mapa debe ser un objeto no vacío {{valor_origen: valor_destino}}"
        )
    out: dict[str, Any] = {}
    for key, val in raw.items():
        k = _mapa_key(key)
        if not k:
            raise ValueError(f"derivadas[{i}] ({nombre}): el mapa tiene una clave vacía")
        if k in out and out[k] != val:
            raise ValueError(f"derivadas[{i}] ({nombre}): el mapa repite «{k}» con destinos distintos")
        out[k] = val
    return out


def _assert_mapa_completo(valores: list[Any], spec: dict[str, Any]) -> None:
    """Un valor sin traducción no se estima: error con los valores que faltan."""
    faltan: list[str] = []
    n = 0
    for raw in valores:
        key = _mapa_key(raw)
        if key in spec["mapa"]:
            continue
        n += 1
        if key not in faltan:
            faltan.append(key)
    if not faltan:
        return
    shown = ", ".join(repr(v) for v in faltan[:_MAPA_SAMPLE_CAP])
    extra = len(faltan) - min(len(faltan), _MAPA_SAMPLE_CAP)
    tail = f" (+{extra})" if extra else ""
    raise ValueError(
        f"derivadas: «{spec['nombre']}» no tiene traducción para {n} fila(s) de «{spec['de']}»: "
        f"{shown}{tail}. No se estima un valor: amplía el mapa con la fuente de negocio o escala."
    )


def _split_part(value: Any, separar: str, parte: int, *, fila: int, nombre: str) -> str:
    """Parte el valor por el separador literal y toma el segmento N (1-based).

    Separador ausente o parte fuera de rango → error nombrando el valor.
    Nunca una celda vacía en silencio.
    """
    text = _cell_text(value)
    if separar not in text:
        raise ValueError(
            f"derivadas: «{nombre}» no puede partir el valor {text!r} de la fila {fila}: "
            f"no aparece el separador {separar!r}"
        )
    parts = text.split(separar)
    if parte > len(parts):
        raise ValueError(
            f"derivadas: «{nombre}» pide la parte {parte} de {text!r} (fila {fila}), "
            f"que solo tiene {len(parts)} segmento(s) al partir por {separar!r}"
        )
    return parts[parte - 1]


def apply_derivadas(filas: list[Any], derivadas: Any) -> list[Any]:
    """Añade columnas derivadas sobre las filas reales. Después de filtro, antes de columnas.

    Tres formas: copia ({nombre, de}), segmento ({nombre, de, separar, parte})
    y constante ({nombre, constante}). No es un lenguaje de expresiones.
    Un nombre que ya existe es error; no se sobrescribe.
    """
    parsed = parse_derivadas(derivadas)
    if parsed is None:
        return list(filas)

    if not filas:
        if any(spec.get("de") for spec in parsed):
            raise ValueError(
                "derivadas: no hay filas en el resultado (0). "
                "Si acabas de filtrar, el filtro dejó el conjunto vacío; "
                "no falta la columna de origen. "
                "Quita el filtro o usa el literal exacto del paso."
            )
        return []

    names = result_column_names(filas)
    originales = set(names)
    seen = set(names)
    for spec in parsed:
        nombre = spec["nombre"]
        if nombre in seen:
            raise ValueError(
                f"derivadas: «{nombre}» ya existe en el resultado; no se sobrescribe"
            )
        fuente = spec.get("de")
        if fuente is not None and fuente not in originales:
            raise ValueError(
                _missing_columns_error(
                    [fuente],
                    filas,
                    prefix="derivadas: columna «de» no presente en el resultado",
                )
            )
        seen.add(nombre)

    if all(isinstance(row, dict) for row in filas):
        lookup = {str(k): k for row in filas for k in row}
        for spec in parsed:
            if "mapa" in spec:
                _assert_mapa_completo([row.get(lookup[spec["de"]]) for row in filas], spec)
        out: list[Any] = []
        for i, row in enumerate(filas, start=1):
            new_row = dict(row)
            for spec in parsed:
                nombre = spec["nombre"]
                if "constante" in spec:
                    new_row[nombre] = spec["constante"]
                    continue
                fuente = spec["de"]
                raw = row.get(lookup[fuente])
                if "mapa" in spec:
                    new_row[nombre] = spec["mapa"][_mapa_key(raw)]
                elif "separar" in spec:
                    new_row[nombre] = _split_part(
                        raw, spec["separar"], spec["parte"], fila=i, nombre=nombre
                    )
                else:
                    new_row[nombre] = raw
            out.append(new_row)
        return out

    matrix = [list(row) if isinstance(row, (list, tuple)) else [row] for row in filas]
    header = [str(c) if c is not None else "" for c in (matrix[0] if matrix else [])]
    index = _first_index(header)
    new_header = header + [spec["nombre"] for spec in parsed]
    for spec in parsed:
        if "mapa" in spec:
            col = index[spec["de"]]
            _assert_mapa_completo([row[col] if col < len(row) else None for row in matrix[1:]], spec)
    out_rows: list[Any] = [new_header]
    for i, row in enumerate(matrix[1:], start=1):
        extra: list[Any] = []
        for spec in parsed:
            if "constante" in spec:
                extra.append(spec["constante"])
                continue
            raw = row[index[spec["de"]]] if index[spec["de"]] < len(row) else None
            if "mapa" in spec:
                extra.append(spec["mapa"][_mapa_key(raw)])
            elif "separar" in spec:
                extra.append(
                    _split_part(
                        raw, spec["separar"], spec["parte"], fila=i, nombre=spec["nombre"]
                    )
                )
            else:
                extra.append(raw)
        out_rows.append(list(row) + extra)
    return out_rows


def _row_width(row: Any) -> int:
    if isinstance(row, dict):
        return len(row)
    if isinstance(row, (list, tuple)):
        return len(row)
    return 1


def _spec_rows(spec: dict[str, Any], *, name: str) -> list[Any]:
    rows = spec.get("filas") or spec.get("rows") or []
    if not isinstance(rows, list):
        raise ValueError(f"filas de «{name}» debe ser una lista")
    return apply_sheet_layout(
        rows,
        cabecera_fila=_as_cabecera_fila(spec.get("cabecera_fila")),
        encabezado=spec.get("encabezado") if isinstance(spec.get("encabezado"), list) else None,
        formato_fecha=_as_formato_fecha(spec.get("formato_fecha")),
    )


def cap_hojas(
    hojas: list[dict[str, Any]],
    *,
    max_celdas: int = MAX_CELDAS_POR_FICHERO,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Recorta por filas si el libro supera el tope. Cabecera de cada hoja se conserva."""
    budget = max(0, int(max_celdas))
    used = 0
    out: list[dict[str, Any]] = []
    truncado = False
    for spec in hojas:
        name = str(spec.get("nombre") or spec.get("name") or "Hoja")
        layout_cabecera = _as_cabecera_fila(spec.get("cabecera_fila"))
        rows = _spec_rows(spec, name=name)
        kept: list[Any] = []
        for i, row in enumerate(rows):
            width = max(1, _row_width(row))
            if used + width > budget:
                if i == 0:
                    raise ValueError(
                        f"La cabecera de «{name}» ({width} celdas) no cabe en el tope de {budget}"
                    )
                truncado = True
                break
            kept.append(row)
            used += width
        else:
            out.append(_spec_tras_cap(spec, kept, layout_cabecera))
            continue
        out.append(_spec_tras_cap(spec, kept, layout_cabecera))
        truncado = True
    aviso = (
        f"devuelto {used} celdas de un libro que superaba el tope de {budget}"
        if truncado
        else None
    )
    return out, {"truncado": truncado, "aviso": aviso, "celdas": used}


def _spec_tras_cap(
    spec: dict[str, Any], kept: list[Any], layout_cabecera: int | None
) -> dict[str, Any]:
    """Tras aplicar el layout, no se vuelve a desplazar. Se conserva la fila de cabecera para el formato."""
    return {
        **spec,
        "filas": kept,
        "cabecera_fila": None,
        "encabezado": None,
        "layout_cabecera": layout_cabecera,
    }


def _sheet_title(spec: dict[str, Any]) -> str:
    return str(spec.get("nombre") or spec.get("name") or "Hoja").strip()[:31] or "Hoja"


def _norm_sheet_name(name: str) -> str:
    return unicodedata.normalize("NFC", name).casefold()


def _row_values(row: Any) -> list[Any]:
    if isinstance(row, dict):
        return list(row.values())
    if isinstance(row, (list, tuple)):
        return list(row)
    return [row]


def _autofilter_start_row(ws: Any) -> int | None:
    ref = str(getattr(getattr(ws, "auto_filter", None), "ref", None) or "").strip()
    if not ref:
        return None
    start = ref.split(":", 1)[0]
    try:
        row, _col = _parse_a1(start)
    except ValueError:
        return None
    return row


def _snapshot_style(cell: Any) -> dict[str, Any]:
    return {
        "font": copy(cell.font),
        "fill": copy(cell.fill),
        "border": copy(cell.border),
        "alignment": copy(cell.alignment),
        "number_format": cell.number_format,
        "protection": copy(cell.protection),
    }


def _apply_style(cell: Any, snap: dict[str, Any]) -> None:
    cell.font = copy(snap["font"])
    cell.fill = copy(snap["fill"])
    cell.border = copy(snap["border"])
    cell.alignment = copy(snap["alignment"])
    cell.number_format = snap["number_format"]
    cell.protection = copy(snap["protection"])


def _classify_template_sheet(sheetnames: list[str], name: str, *, hojas_n: int) -> str:
    """Cómo se reutilizaría una hoja de plantilla: exacta, normalizada, unica o creada."""
    if name in sheetnames:
        return "exacta"
    folded = {_norm_sheet_name(existing): existing for existing in sheetnames}
    if folded.get(_norm_sheet_name(name)):
        return "normalizada"
    if hojas_n == 1 and len(sheetnames) == 1:
        return "unica"
    return "creada"


def _template_sheet(wb: Any, name: str, *, hojas_n: int) -> tuple[Any, str]:
    how = _classify_template_sheet(list(wb.sheetnames), name, hojas_n=hojas_n)
    if how == "exacta":
        return wb[name], how
    if how == "normalizada":
        folded = {_norm_sheet_name(existing): existing for existing in wb.sheetnames}
        match = folded[_norm_sheet_name(name)]
        ws = wb[match]
        if match != name:
            ws.title = name
        return ws, how
    if how == "unica":
        ws = wb[wb.sheetnames[0]]
        if ws.title != name:
            ws.title = name
        return ws, how
    return wb.create_sheet(title=name), "creada"


def _plantilla_mismatch_error(missing: list[str], template_sheets: list[str]) -> str:
    if len(missing) == 1:
        pedidas = f"la hoja «{missing[0]}»"
    else:
        listed = ", ".join(f"«{n}»" for n in missing)
        pedidas = f"las hojas {listed}"
    if len(template_sheets) > 1:
        tienen = f"tiene más de una hoja ({', '.join(template_sheets)})"
    elif template_sheets:
        tienen = f"tiene la hoja «{template_sheets[0]}»"
    else:
        tienen = "no tiene hojas"
    return (
        f"La plantilla no contiene {pedidas} y {tienen}: no se puede aplicar su formato. "
        "Revisa el plantilla_file_id; probablemente corresponde a otro fichero del ciclo."
    )


def _fill_template_sheet(
    ws: Any,
    rows: list[Any],
    *,
    formato_fecha: str | None,
    cabecera_fila: int | None,
) -> None:
    """Escribe valores sobre la hoja. Las celdas que ya existían conservan el estilo."""
    orig_rows = int(ws.max_row or 0)
    orig_cols = int(ws.max_column or 0)
    header_at = cabecera_fila or _autofilter_start_row(ws) or 1
    data_style_row = header_at + 1 if orig_rows >= header_at + 1 else None
    sample: dict[int, dict[str, Any]] = {}
    if data_style_row:
        for col in range(1, orig_cols + 1):
            sample[col] = _snapshot_style(ws.cell(data_style_row, col))
    header_num_fmt: dict[int, str] = {}
    if header_at <= orig_rows:
        for col in range(1, orig_cols + 1):
            header_num_fmt[col] = ws.cell(header_at, col).number_format
    filter_start = _autofilter_start_row(ws)
    col_widths = {
        letter: dim.width
        for letter, dim in ws.column_dimensions.items()
        if getattr(dim, "width", None) is not None
    }

    written_rows = len(rows)
    written_cols = max((_row_width(row) for row in rows), default=0)

    for r_idx, row in enumerate(rows, start=1):
        values = _row_values(row)
        width = max(written_cols, len(values))
        for c_idx in range(1, width + 1):
            value = values[c_idx - 1] if c_idx <= len(values) else None
            if formato_fecha:
                value = _iso_date_back(value)
            cell = ws.cell(r_idx, c_idx, value)
            if r_idx > orig_rows:
                if c_idx in sample:
                    _apply_style(cell, sample[c_idx])
                elif c_idx in header_num_fmt:
                    cell.number_format = header_num_fmt[c_idx]
            if formato_fecha and isinstance(cell.value, date) and not isinstance(cell.value, datetime):
                cell.number_format = formato_fecha

    if orig_rows > 0 and orig_cols > 0:
        for r_idx in range(1, orig_rows + 1):
            for c_idx in range(1, orig_cols + 1):
                if r_idx > written_rows or c_idx > written_cols:
                    ws.cell(r_idx, c_idx).value = None

    if written_cols > 0 and orig_cols > written_cols:
        ws.delete_cols(written_cols + 1, orig_cols - written_cols)
    current_max = int(ws.max_row or 0)
    if written_rows >= 0 and current_max > written_rows:
        ws.delete_rows(written_rows + 1, current_max - written_rows)

    for letter, width in col_widths.items():
        if not letter.isalpha():
            continue
        if column_index_from_string(letter) <= written_cols:
            ws.column_dimensions[letter].width = width

    if filter_start and written_rows >= filter_start and written_cols >= 1:
        ws.auto_filter.ref = (
            f"{get_column_letter(1)}{filter_start}:"
            f"{get_column_letter(written_cols)}{written_rows}"
        )


def _write_into_template(
    hojas: list[dict[str, Any]], plantilla: bytes
) -> tuple[bytes, dict[str, Any]]:
    if not plantilla:
        raise ValueError("La plantilla está vacía")
    try:
        wb = load_workbook(io.BytesIO(plantilla))
    except Exception as exc:
        raise ValueError(f"La plantilla no es un Excel válido: {exc}") from exc
    plantilla_hojas = list(wb.sheetnames)
    hojas_n = len(hojas)
    wanted: list[str] = []
    resoluciones: list[dict[str, str]] = []
    for spec in hojas:
        name = _sheet_title(spec)
        wanted.append(name)
        how = _classify_template_sheet(plantilla_hojas, name, hojas_n=hojas_n)
        resoluciones.append({"hoja": name, "plantilla_hoja": how})
    created = [item["hoja"] for item in resoluciones if item["plantilla_hoja"] == "creada"]
    if created:
        raise ValueError(_plantilla_mismatch_error(created, plantilla_hojas))
    for spec in hojas:
        name = _sheet_title(spec)
        rows = _spec_rows(spec, name=name)
        ws, _how = _template_sheet(wb, name, hojas_n=hojas_n)
        _fill_template_sheet(
            ws,
            rows,
            formato_fecha=_as_formato_fecha(spec.get("formato_fecha")),
            cabecera_fila=_as_cabecera_fila(
                spec.get("layout_cabecera") or spec.get("cabecera_fila")
            ),
        )
    for extra in list(wb.sheetnames):
        if extra not in wanted:
            wb.remove(wb[extra])
    for i, name in enumerate(wanted):
        current = wb.sheetnames.index(name)
        offset = i - current
        if offset:
            wb.move_sheet(name, offset=offset)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), {
        "plantilla": {
            "hojas": plantilla_hojas,
            "aplicada": True,
            "resoluciones": resoluciones,
        },
        "resoluciones": resoluciones,
    }


def write_workbook_with_meta(
    hojas: list[dict[str, Any]], plantilla: bytes | None = None
) -> tuple[bytes, dict[str, Any]]:
    """Igual que write_workbook, más cómo se resolvió cada hoja de plantilla."""
    if not hojas:
        raise ValueError("excel_escribir requiere al menos una hoja")
    if plantilla:
        return _write_into_template(hojas, plantilla)
    content = _write_blank_workbook(hojas)
    return content, {"plantilla": None, "resoluciones": []}


def write_workbook(hojas: list[dict[str, Any]], plantilla: bytes | None = None) -> bytes:
    content, _meta = write_workbook_with_meta(hojas, plantilla=plantilla)
    return content


def _write_blank_workbook(hojas: list[dict[str, Any]]) -> bytes:
    wb = Workbook()
    default = wb.active
    first = True
    for spec in hojas:
        name = _sheet_title(spec)
        rows = _spec_rows(spec, name=name)
        ws = default if first else wb.create_sheet(title=name)
        if first:
            ws.title = name
            first = False
        fmt = _as_formato_fecha(spec.get("formato_fecha"))
        for row in rows:
            ws.append(_row_values(row))
            if not fmt:
                continue
            for cell in ws[ws.max_row]:
                if isinstance(cell.value, date) and not isinstance(cell.value, datetime):
                    cell.number_format = fmt
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
