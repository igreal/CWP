"""tabla_limpiar: limpieza determinista de inventarios CSV/xlsx."""
from __future__ import annotations

import base64
import csv
import io
import json
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from servers.utils_server import tabla_limpiar  # noqa: E402
from shared.table_clean import clean_table  # noqa: E402

HEADER = ["id_destino_ruta", "ruta", "tipo", "id_expediente", "nombre_doc", "matricula_doc"]
REGLAS = dict(
    quitar_vacias='["id_destino_ruta", "id_expediente", "matricula_doc"]',
    conservar_columna="id_expediente",
    conservar_valores="100,200,300",
    quitar_si_contiene='{"matricula_doc": ["SCXX"]}',
)


def _rows() -> list[list[str]]:
    return [
        ["1", "r/a", "AI", "100", "doc1.pdf", "MT01"],   # se queda
        ["", "r/b", "AI", "100", "doc2.pdf", "MT02"],    # vacía en A
        ["3", "r/c", "AI", "", "doc3.pdf", "MT03"],      # vacía en D
        ["4", "r/d", "AI", "999", "doc4.pdf", "MT04"],   # fuera del perímetro
        ["5", "r/e", "AI", "200", "doc5.pdf", ""],       # vacía en F
        ["6", "r/f", "AI", "200", "doc6.pdf", "AB-SCXX-1"],  # contiene SCXX
        ["7", "r/g", "AI", "200", "doc7.pdf", "MT07"],   # se queda
        ["", "", "", "", "", ""],                        # en blanco
    ]


def _csv_bytes(delim: str = ";", enc: str = "utf-8-sig") -> bytes:
    buf = io.StringIO(newline="")
    w = csv.writer(buf, delimiter=delim, lineterminator="\r\n")
    w.writerow(HEADER)
    for r in _rows():
        w.writerow(r)
    return buf.getvalue().encode(enc)


def test_csv_reglas_en_orden_y_recuentos():
    data, ctype, stats = clean_table(_csv_bytes(), nombre="AAII_VAYS20260901.csv", **REGLAS)
    assert ctype == "text/csv"
    assert stats["filas_entrada"] == 8
    assert stats["filas_en_blanco"] == 1
    assert stats["eliminadas"]["vacias"] == {"id_destino_ruta": 1, "id_expediente": 1, "matricula_doc": 1}
    assert stats["eliminadas"]["fuera_de_lista"] == 1
    assert stats["eliminadas"]["contiene"] == {"matricula_doc": 1}
    assert stats["filas_salida"] == 2
    assert stats["valores_sin_filas"] == ["300"]
    assert stats["separador"] == ";"
    assert data[:3] == b"\xef\xbb\xbf"
    text = data.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text), delimiter=";"))
    assert rows[0] == HEADER
    assert [r[0] for r in rows[1:]] == ["1", "7"]
    assert "\r\n" in text


def test_csv_coma_y_cp1252():
    raw = _csv_bytes(delim=",", enc="cp1252").replace(b"doc1.pdf", "dóc1.pdf".encode("cp1252"))
    data, _ctype, stats = clean_table(raw, nombre="x.csv", **REGLAS)
    assert stats["separador"] == ","
    assert stats["codificacion"] == "cp1252"
    assert "dóc1.pdf" in data.decode("cp1252")


def test_ids_numericos_en_xlsx_casan_con_lista_de_texto():
    wb = Workbook()
    ws = wb.active
    ws.title = "Inventario"
    ws.append(HEADER)
    ws.append([1, "r", "AI", 100.0, "d", "MT"])
    ws.append([2, "r", "AI", 101, "d", "MT"])
    buf = io.BytesIO()
    wb.save(buf)
    data, _ctype, stats = clean_table(
        buf.getvalue(), nombre="inv.xlsx",
        conservar_columna="id_expediente", conservar_valores="100",
    )
    assert stats["formato"] == "xlsx"
    assert stats["filas_salida"] == 1
    out = load_workbook(io.BytesIO(data))
    assert out.sheetnames == ["Inventario"]
    assert [r[0] for r in out.active.iter_rows(min_row=2, values_only=True)] == [1]


def test_columna_inexistente_lista_disponibles():
    with pytest.raises(ValueError) as exc:
        clean_table(_csv_bytes(), nombre="x.csv", quitar_vacias="NO_EXISTE")
    assert "NO_EXISTE" in str(exc.value)
    assert "id_expediente" in str(exc.value)


def test_lista_vacia_no_borra_todo():
    with pytest.raises(ValueError, match="conservar_valores está vacío"):
        clean_table(_csv_bytes(), nombre="x.csv", conservar_columna="id_expediente", conservar_valores="")


def test_sin_reglas_es_error():
    with pytest.raises(ValueError, match="al menos una regla"):
        clean_table(_csv_bytes(), nombre="x.csv")


def test_tool_devuelve_artefacto_y_no_filas():
    out = json.loads(tabla_limpiar(
        nombre_salida="AAII_9930_20260916_1030.csv",
        file_id="f1",
        content_base64=base64.b64encode(_csv_bytes()).decode(),
        nombre="AAII_VAYS20260901.csv",
        key="inventario_aaii",
        quitar_vacias=REGLAS["quitar_vacias"],
        conservar_columna="id_expediente",
        conservar_valores="100,200,300",
        quitar_si_contiene_json=REGLAS["quitar_si_contiene"],
    ))
    assert out["ok"] is True, out
    assert out["filas_salida"] == 2
    art = out["_kiril_artifact"]
    assert art["filename"] == "AAII_9930_20260916_1030.csv"
    assert art["content_type"] == "text/csv"
    assert art["context_key"] == "inventario_aaii"
    visible = json.dumps({k: v for k, v in out.items() if k != "_kiril_artifact"})
    assert "doc1.pdf" not in visible and "MT01" not in visible


def test_tool_extension_incoherente():
    out = json.loads(tabla_limpiar(
        nombre_salida="salida.xlsx",
        content_base64=base64.b64encode(_csv_bytes()).decode(),
        nombre="entrada.csv",
        quitar_vacias="id_expediente",
    ))
    assert out["ok"] is False
    assert ".csv" in out["error"]


def test_tool_avisa_si_sanea_el_nombre():
    out = json.loads(tabla_limpiar(
        nombre_salida="01/09/2026_AAII.csv",
        content_base64=base64.b64encode(_csv_bytes()).decode(),
        nombre="entrada.csv",
        quitar_vacias="id_expediente",
    ))
    assert out["ok"] is True
    assert out["nombre"] == "2026_AAII.csv"
    assert "01/09/2026_AAII.csv" in out["aviso"]
    assert "2026_AAII.csv" in out["aviso"]
