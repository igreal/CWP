"""Excel y filesystem del MCP utils."""
from __future__ import annotations

import base64
import io
import json
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

import pytest
from openpyxl import Workbook
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.excel_utils import (
    MAX_CELDAS_POR_FICHERO,
    MAX_CELDAS_POR_LECTURA,
    apply_derivadas,
    apply_sheet_layout,
    assert_columnas_conservan_derivadas,
    assert_filtro_dejo_filas,
    cap_hojas,
    extract_filas,
    filter_filas,
    project_filas,
    read_range,
    resolve_hoja_name,
    validate_workbook,
    workbook_metadata,
    write_workbook,
)
from shared.fs_sandbox import list_dir, resolve_safe, safe_filename, write_bytes

ANEXO1_HEADERS = ["ID_ACTIVO_SAREB", "DES_SERVICER_COMERCIAL", "ESTRATEGIA"]


def _anexo1_like_workbook(n_activos: int = 63) -> bytes:
    """Anexo1: fila 1 = Particularidades, cabecera en la 5, luego n activos.

    4 preámbulos + cabecera + n_activos = 5 + n_activos filas (68 si n=63).
    """
    preamble = [
        ["Particularidades", "", ""],
        ["", "", ""],
        ["", "", ""],
        ["", "", ""],
        list(ANEXO1_HEADERS),
    ]
    data = [[f"ID-{i:03d}", "Anticipa", "VAyS"] for i in range(1, n_activos + 1)]
    return write_workbook([{"nombre": "Perímetro", "filas": preamble + data}])


def _inject_formula_cache(xlsx: bytes, cell: str, cached: str) -> bytes:
    """Escribe el valor cacheado de una fórmula para poder leerlo con data_only."""
    src = io.BytesIO(xlsx)
    dst = io.BytesIO()
    pattern = re.compile(
        rf'(<c r="{re.escape(cell)}"[^>]*>)(<f[\s\S]*?</f>)(?:<v>[\s\S]*?</v>)?',
    )
    found = False
    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            payload = zin.read(info.filename)
            if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", info.filename):
                text, n = pattern.subn(rf"\g<1>\g<2><v>{cached}</v>", payload.decode("utf-8"), count=1)
                if n:
                    found = True
                    payload = text.encode("utf-8")
            zout.writestr(info, payload)
    if not found:
        raise AssertionError(f"No se encontró la fórmula en {cell}")
    return dst.getvalue()


def _catalogo_workbook() -> bytes:
    """Excel ajeno a VAyS: cabecera en fila 1, celdas combinadas, fecha y fórmula."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Pedidos"
    ws["A1"] = "sku"
    ws["B1"] = "fecha"
    ws["C1"] = "total"
    ws.merge_cells("D1:E1")
    ws["D1"] = "observaciones"
    ws["A2"] = "TU-01"
    ws["B2"] = date(2026, 3, 15)
    ws["C2"] = "=10+5"
    buf = io.BytesIO()
    wb.save(buf)
    return _inject_formula_cache(buf.getvalue(), "C2", "15")


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setenv("UTILS_FS_ROOT", str(tmp_path))
    from shared import fs_sandbox

    fs_sandbox.fs_root()
    return tmp_path


def test_excel_write_read_roundtrip():
    content = write_workbook([
        {"nombre": "Alpha", "filas": [["id", "fecha"], ["A-1", "2026-09-01"]]},
        {"nombre": "Beta", "filas": [["codigo"], ["X"]]},
    ])
    parsed = read_range(content, desde="A1")
    assert parsed["ok"] is True
    assert parsed["hoja"] == "Alpha"
    assert parsed["celdas"][0] == ["id", "fecha"]
    assert parsed["celdas"][1][0] == "A-1"
    assert parsed["filas_devueltas"] == 2
    assert parsed["ultima_fila"] == 2
    assert parsed["ultima_columna"] == 2
    assert parsed["truncado"] is False
    assert parsed["rango"] == "A1:B2"


def test_excel_metadatos_reports_real_row_count():
    content = _anexo1_like_workbook(63)
    meta = workbook_metadata(content)
    assert meta["ok"] is True
    hoja = meta["hojas"][0]
    assert hoja["nombre"] == "Perímetro"
    assert hoja["ultima_fila"] == 68
    assert hoja["ultima_columna"] == 3
    assert "C68" in hoja["dimension"]
    assert "filas_total" not in hoja
    assert "columnas_total" not in hoja


def test_excel_rango_preview_is_literal_cells():
    content = _anexo1_like_workbook(63)
    parsed = read_range(content, desde="A1", hasta="C15")
    assert parsed["ok"] is True
    assert parsed["rango"] == "A1:C15"
    assert parsed["filas_devueltas"] == 15
    assert parsed["ultima_fila"] == 68
    assert parsed["ultima_columna"] == 3
    assert parsed["truncado"] is False
    assert parsed["aviso"] is None
    assert parsed["celdas"][0] == ["Particularidades", None, None]
    assert parsed["celdas"][1] == [None, None, None]
    assert parsed["celdas"][4] == ANEXO1_HEADERS
    assert all(cell is None or cell != "" for row in parsed["celdas"] for cell in row)


def test_excel_rango_from_row_6_returns_63_rows():
    content = _anexo1_like_workbook(63)
    parsed = read_range(content, desde="A6")
    assert parsed["filas_devueltas"] == 63
    assert parsed["truncado"] is False
    assert parsed["rango"] == "A6:C68"
    assert parsed["celdas"][0][0] == "ID-001"
    assert parsed["celdas"][-1][0] == "ID-063"
    ids = [row[0] for row in parsed["celdas"]]
    assert len(set(ids)) == 63


def test_excel_leer_and_read_workbook_removed():
    import shared.excel_utils as eu
    import servers.utils_server as us

    assert not hasattr(us, "excel_leer")
    assert not hasattr(eu, "read_workbook")


def test_excel_rango_generic_workbook_not_vays():
    content = _catalogo_workbook()
    parsed = read_range(content, desde="A1", hasta="E2")
    assert parsed["ok"] is True
    assert parsed["hoja"] == "Pedidos"
    assert parsed["rango"] == "A1:E2"
    assert parsed["celdas"][0] == ["sku", "fecha", "total", "observaciones", None]
    assert parsed["celdas"][1][0] == "TU-01"
    assert parsed["celdas"][1][1] == "2026-03-15"
    assert parsed["celdas"][1][2] == 15
    assert parsed["celdas"][1][3] is None
    assert parsed["celdas"][1][4] is None
    assert all(cell is None or cell != "" for row in parsed["celdas"] for cell in row)


def test_excel_rango_caps_by_cells_and_says_where_to_continue():
    n_cols = 454
    n_rows = 21
    rows = [[f"C{i}" for i in range(n_cols)]] + [
        [j] + [""] * (n_cols - 1) for j in range(1, n_rows)
    ]
    content = write_workbook([{"nombre": "Ancha", "filas": rows}])
    last_col = get_column_letter(n_cols)
    parsed = read_range(content, desde="A1")
    filas_ok = MAX_CELDAS_POR_LECTURA // n_cols
    assert filas_ok < n_rows
    assert parsed["filas_devueltas"] == filas_ok
    assert parsed["filas_devueltas"] * n_cols <= MAX_CELDAS_POR_LECTURA
    assert parsed["truncado"] is True
    assert parsed["rango"] == f"A1:{last_col}{filas_ok}"
    assert parsed["aviso"] == (
        f"devuelto A1:{last_col}{filas_ok} de A1:{last_col}{n_rows}; "
        f"continúa en A{filas_ok + 1}"
    )


def test_utils_server_excel_metadatos_and_rango(sandbox):
    from servers.utils_server import excel_metadatos, excel_rango

    content = _anexo1_like_workbook(63)
    b64 = base64.b64encode(content).decode("ascii")
    meta = json.loads(excel_metadatos(content_base64=b64))
    assert meta["ok"] is True
    assert meta["hojas"][0]["ultima_fila"] == 68
    assert "filas_total" not in meta["hojas"][0]

    preview = json.loads(excel_rango(content_base64=b64, desde="A1", hasta="C15"))
    assert preview["ok"] is True
    assert preview["celdas"][0] == ["Particularidades", None, None]
    assert preview["celdas"][4] == ANEXO1_HEADERS
    assert preview["filas_devueltas"] == 15

    data = json.loads(excel_rango(content_base64=b64, desde="A6"))
    assert data["filas_devueltas"] == 63
    assert data["truncado"] is False

    first_sheet = json.loads(excel_rango(content_base64=b64, hoja=0, desde="A5", hasta="C5"))
    assert first_sheet["ok"] is True
    assert first_sheet["hoja"] == "Perímetro"
    assert first_sheet["celdas"][0] == ANEXO1_HEADERS


def test_excel_rango_hoja_index():
    content = _anexo1_like_workbook(3)
    parsed = read_range(content, hoja=0, desde="A5", hasta="C5")
    assert parsed["hoja"] == "Perímetro"
    assert parsed["celdas"][0] == ANEXO1_HEADERS


def test_resolve_hoja_name():
    from shared.excel_utils import resolve_hoja_name

    names = ["Hoja1", "Hoja2"]
    assert resolve_hoja_name("", names) == "Hoja1"
    assert resolve_hoja_name(0, names) == "Hoja1"
    assert resolve_hoja_name(1, names) == "Hoja2"
    assert resolve_hoja_name("Hoja2", names) == "Hoja2"
    assert resolve_hoja_name("1", names) == "Hoja2"
    with pytest.raises(ValueError, match="fuera de rango"):
        resolve_hoja_name(9, names)


def test_excel_validar_tres_pestanas():
    few = write_workbook([{"nombre": "A", "filas": [["x"]]}])
    assert validate_workbook(few, plantilla="tres_pestanas")["ok"] is False
    header_a1 = write_workbook([
        {"nombre": "A", "filas": [["x"]]},
        {"nombre": "B", "filas": [["x"]]},
        {"nombre": "C", "filas": [["x"]]},
    ])
    bad = validate_workbook(header_a1, plantilla="tres_pestanas")
    assert bad["ok"] is False
    assert any("fila 5" in err for err in bad["errores"])
    rosa = [
        ["Particularidades"],
        ["Plazo"],
        [None],
        [None],
        ["ID", "NOM"],
        [1, "a"],
    ]
    ok = write_workbook([
        {"nombre": "A", "filas": rosa},
        {"nombre": "B", "filas": rosa},
        {"nombre": "C", "filas": rosa},
    ])
    assert validate_workbook(ok, plantilla="tres_pestanas")["ok"] is True


def test_excel_validar_tabla_pegada_en_a1_no_pasa_tres_pestanas():
    """Cabecera en fila 1 y datos en 3-4: la fila 5 no vacía no basta."""
    dumped = [
        ["ID_ACTIVO_SAREB", "ESTRATEGIA"],
        [351568, "A12"],
        [14001316, "A14"],
        [168016, "B14"],
        [160808, "A12"],
    ]
    content = write_workbook([
        {"nombre": "Perimetro", "filas": dumped},
        {"nombre": "Bucket", "filas": dumped},
        {"nombre": "PS", "filas": dumped},
    ])
    bad = validate_workbook(content, plantilla="tres_pestanas")
    assert bad["ok"] is False
    assert any("vacía" in err for err in bad["errores"])


def test_excel_validar_columnas_en_fila_de_cabecera():
    rosa = [
        ["Particularidades"],
        ["Plazo:"],
        [],
        [],
        ["PROYECTO", "VALOR"],
        [9787, "VAYS20260801"],
    ]
    content = write_workbook([{"nombre": "S", "filas": rosa}])
    bad = validate_workbook(content, columnas_requeridas=["PROYECTO", "VALOR"])
    assert bad["ok"] is False
    good = validate_workbook(
        content,
        cabecera_fila=5,
        columnas_requeridas=["PROYECTO", "VALOR"],
    )
    assert good["ok"] is True
    exact = validate_workbook(
        content,
        cabecera_fila=5,
        columnas_requeridas=["VALOR", "PROYECTO"],
        columnas_exactas=True,
    )
    assert exact["ok"] is False


def test_excel_validar_columnas():
    content = write_workbook([{"nombre": "P", "filas": [["id", "fecha"], [1, 2]]}])
    bad = validate_workbook(content, columnas_requeridas=["id", "importe"])
    assert bad["ok"] is False
    assert "importe" in bad["errores"][0]
    good = validate_workbook(content, columnas_requeridas=["id", "fecha"])
    assert good["ok"] is True


def test_fs_rejects_escape(sandbox):
    with pytest.raises(ValueError):
        resolve_safe("../etc/passwd")


def test_fs_deposit_and_list(sandbox):
    write_bytes("deposito/tubo.xlsx", b"abc", allow_deposito=True)
    items = list_dir("deposito")
    assert any(i["nombre"] == "tubo.xlsx" for i in items)


def test_fs_rename_cannot_touch_deposito(sandbox):
    write_bytes("work/a.txt", b"hola", allow_deposito=False)
    with pytest.raises(ValueError, match="depósito"):
        resolve_safe("deposito/a.txt", allow_deposito=False)


def test_safe_filename_strips_paths():
    assert safe_filename("../../x.xlsx") == "x.xlsx"
    assert ".." not in safe_filename("a/b/c")


def test_utils_server_excel_escribir_artifact(sandbox):
    from servers.utils_server import excel_escribir

    raw = excel_escribir(
        "tubo.xlsx",
        json.dumps([{"nombre": "T", "filas": [["a"], ["b"]]}]),
        key="tubo",
    )
    data = json.loads(raw)
    assert data["ok"] is True
    art = data["_kiril_artifact"]
    assert art["context_key"] == "tubo"
    assert art["custodiar"] is True
    decoded = base64.b64decode(art["content_base64"])
    assert decoded[:2] == b"PK"


def test_project_filas_dicts_and_columnas():
    filas = [
        {"ID_SAREB": "6674", "EXTRA": "x", "ESTRATEGIA": "VAyS"},
        {"ID_SAREB": "5319", "EXTRA": "y", "ESTRATEGIA": "VAyS"},
    ]
    all_rows = project_filas(filas)
    assert all_rows[0] == ["ID_SAREB", "EXTRA", "ESTRATEGIA"]
    assert all_rows[1][0] == "6674"
    projected = project_filas(filas, ["ID_SAREB", "ESTRATEGIA"])
    assert projected == [["ID_SAREB", "ESTRATEGIA"], ["6674", "VAyS"], ["5319", "VAyS"]]


def test_extract_filas_from_mcp_wrapper():
    assert extract_filas({"data": {"filas": [{"a": 1}]}}) == [{"a": 1}]
    assert extract_filas({"celdas": [["h"], ["1"]]}) == [["h"], ["1"]]
    assert extract_filas({"ok": True, "total": 0}) is None


def test_cap_hojas_warns_when_truncated():
    hojas = [{"nombre": "A", "filas": [[f"c{i}"] for i in range(10)]}]
    out, meta = cap_hojas(hojas, max_celdas=4)
    assert meta["truncado"] is True
    assert meta["aviso"]
    assert len(out[0]["filas"]) == 4
    assert MAX_CELDAS_POR_FICHERO >= 250_000


def test_excel_escribir_hojas_json_small_table(sandbox):
    from servers.utils_server import excel_escribir

    raw = excel_escribir(
        nombre="reservados.xlsx",
        hojas_json=json.dumps([{"nombre": "Reservados", "filas": [["id"], ["1"], ["2"]]}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert data.get("referencias") is None
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    parsed = read_range(content, hoja="Reservados")
    assert parsed["celdas"] == [["id"], ["1"], ["2"]]


def test_excel_escribir_hojas_ref_without_payload_errors(sandbox):
    from servers.utils_server import excel_escribir

    raw = excel_escribir(
        nombre="trabajo.xlsx",
        hojas_ref=json.dumps([{"hoja": "Perimetro", "desde": "paso:7"}]),
    )
    data = json.loads(raw)
    assert data["ok"] is False
    assert "hidratado" in data["error"]
    assert data["referencias"] == [{"hoja": "Perimetro", "desde": "paso:7"}]


def test_excel_escribir_hojas_payload_five_real_assets(sandbox):
    from servers.utils_server import excel_escribir

    ids = ["6674", "5319", "6003", "8257", "8982"]
    perimetro = [["ID_ACTIVO_SAREB", "DES_SERVICER_COMERCIAL", "ESTRATEGIA"]] + [
        [i, "Anticipa", "VAyS"] for i in ids
    ]
    bucket = [["ID_SAREB", "COD_INMUEBLE_COMPLETO", "DES_BUCKET_BALANCE"]] + [
        [i, f"CH-{i}", "Activo"] for i in ids
    ]
    ps = [["CODIGO_INMUEBLE_COMPLETO", "COL_A", "COL_B"]] + [
        [f"CH-{i}", f"a-{i}", f"b-{i}"] for i in ids
    ]
    raw = excel_escribir(
        nombre="excel_trabajo.xlsx",
        hojas_ref=json.dumps([
            {"hoja": "Perimetro", "desde": "paso:7"},
            {"hoja": "Bucket", "desde": "paso:8", "columnas": ["ID_SAREB", "COD_INMUEBLE_COMPLETO"]},
            {"hoja": "PS", "desde": "paso:9"},
        ]),
        hojas_payload=json.dumps([
            {"nombre": "Perimetro", "filas": perimetro},
            {"nombre": "Bucket", "filas": bucket},
            {"nombre": "PS", "filas": ps},
        ]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert data["referencias"][0]["desde"] == "paso:7"
    assert "6674" not in json.dumps(data["referencias"])
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    peri = read_range(content, hoja="Perimetro")
    assert [row[0] for row in peri["celdas"][1:]] == ids
    assert peri["filas_devueltas"] == 6


def test_excel_escribir_hojas_payload_63_wide_ps(sandbox):
    from servers.utils_server import excel_escribir

    ids = [f"{6000 + i}" for i in range(63)]
    wide_header = [f"COL_{j}" for j in range(80)]
    ps = [wide_header] + [[f"{aid}-{j}" for j in range(80)] for aid in ids]
    raw = excel_escribir(
        nombre="excel_63.xlsx",
        hojas_ref=json.dumps([{"hoja": "PS", "desde": "paso:9"}]),
        hojas_payload=json.dumps([{"nombre": "PS", "filas": ps}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert data["truncado"] is False
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    parsed = read_range(content, hoja="PS", hasta="A64")
    assert parsed["filas_devueltas"] == 64
    assert parsed["celdas"][1][0] == "6000-0"
    assert parsed["celdas"][63][0] == "6062-0"


def _ps_duplicada(
    codigos: list[str],
    grupos: tuple[str, str],
    *,
    col_id: str = "CODIGO",
    col_grupo: str = "GRUPO",
) -> list[list[str]]:
    """Dos filas por código, una por grupo. Datos de ejemplo; la lógica no los conoce."""
    rows: list[list[str]] = [[col_id, col_grupo]]
    for codigo in codigos:
        for grupo in grupos:
            rows.append([codigo, grupo])
    return rows


def test_filter_filas_literal_and_missing_column():
    filas = [
        {"CODIGO": "A-1", "GRUPO": "Alfa"},
        {"CODIGO": "A-1", "GRUPO": "Beta"},
        {"CODIGO": "A-2", "GRUPO": "Alfa"},
    ]
    kept = filter_filas(filas, {"GRUPO": "Alfa"})
    assert [row["CODIGO"] for row in kept] == ["A-1", "A-2"]
    with pytest.raises(ValueError, match="COLUMNA_INEXISTENTE"):
        filter_filas(filas, {"COLUMNA_INEXISTENTE": "x"})


def test_filter_filas_or_and_and_exact_text():
    filas = [
        {"ID": "1", "TIPO": "A", "ESTADO": "ok"},
        {"ID": "2", "TIPO": "B", "ESTADO": "ok"},
        {"ID": "3", "TIPO": "A", "ESTADO": "ko"},
        {"ID": "4", "TIPO": "C", "ESTADO": "ok"},
    ]
    por_or = filter_filas(filas, {"TIPO": ["A", "B"]})
    assert [row["ID"] for row in por_or] == ["1", "2", "3"]
    por_and = filter_filas(filas, {"TIPO": "A", "ESTADO": "ok"})
    assert [row["ID"] for row in por_and] == ["1"]
    assert filter_filas(filas, {"TIPO": "a"}) == []


def test_excel_escribir_hojas_ref_filtro_diez_a_cinco(sandbox):
    from servers.utils_server import excel_escribir

    grupos = ("SAREB S.A.", "SOCIEDAD NO INVENTARIABLE")
    codigos = [f"PK-{i:03d}" for i in range(5)]
    ps = _ps_duplicada(codigos, grupos, col_id="CODIGO_INMUEBLE_COMPLETO", col_grupo="SOCIEDAD")
    assert len(ps) == 11
    raw = excel_escribir(
        nombre="trabajo.xlsx",
        hojas_ref=json.dumps([
            {"hoja": "PS", "desde": "paso:10", "filtro": {"SOCIEDAD": "SAREB S.A."}},
        ]),
        hojas_payload=json.dumps([{"nombre": "PS", "filas": ps}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    ref = data["referencias"][0]
    assert ref["filtro"] == {"SOCIEDAD": "SAREB S.A."}
    assert ref["filas_entrada"] == 10
    assert ref["filas_salida"] == 5
    dumped = json.dumps(data["referencias"])
    assert "PK-000" not in dumped
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    parsed = read_range(content, hoja="PS")
    assert parsed["filas_devueltas"] == 6
    assert [row[0] for row in parsed["celdas"][1:]] == codigos
    assert {row[1] for row in parsed["celdas"][1:]} == {"SAREB S.A."}


def test_excel_escribir_respeta_recuento_ya_aplicado(sandbox):
    """Si Kiril ya recortó, la traza conserva 10→5 y no vuelve a filtrar."""
    from servers.utils_server import excel_escribir

    ps = [["CODIGO", "SOCIEDAD"]] + [[f"PK-{i:03d}", "SAREB S.A."] for i in range(5)]
    raw = excel_escribir(
        nombre="ya_filtrado.xlsx",
        hojas_ref=json.dumps([{
            "hoja": "PS",
            "desde": "paso:10",
            "filtro": {"SOCIEDAD": "SAREB S.A."},
            "filas_entrada": 10,
            "filas_salida": 5,
        }]),
        hojas_payload=json.dumps([{"nombre": "PS", "filas": ps}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert data["referencias"][0]["filas_entrada"] == 10
    assert data["referencias"][0]["filas_salida"] == 5
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    parsed = read_range(content, hoja="PS")
    assert parsed["filas_devueltas"] == 6


def test_excel_escribir_sin_filtro_igual_que_hoy(sandbox):
    from servers.utils_server import excel_escribir

    ps = _ps_duplicada(["A", "B"], ("X", "Y"))
    raw = excel_escribir(
        nombre="sin_filtro.xlsx",
        hojas_ref=json.dumps([{"hoja": "PS", "desde": "paso:9"}]),
        hojas_payload=json.dumps([{"nombre": "PS", "filas": ps}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert "filtro" not in data["referencias"][0]
    assert "filas_entrada" not in data["referencias"][0]
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    parsed = read_range(content, hoja="PS")
    assert parsed["filas_devueltas"] == 5


def test_excel_escribir_filtro_columna_inexistente(sandbox):
    from servers.utils_server import excel_escribir

    raw = excel_escribir(
        nombre="x.xlsx",
        hojas_ref=json.dumps([
            {"hoja": "PS", "desde": "paso:10", "filtro": {"NO_EXISTE": "x"}},
        ]),
        hojas_payload=json.dumps([{"nombre": "PS", "filas": [["CODIGO"], ["A"]]}]),
    )
    data = json.loads(raw)
    assert data["ok"] is False
    assert "NO_EXISTE" in data["error"]


def test_excel_escribir_filtro_or_and(sandbox):
    from servers.utils_server import excel_escribir

    filas = [
        ["ID", "TIPO", "ESTADO"],
        ["1", "A", "ok"],
        ["2", "B", "ok"],
        ["3", "A", "ko"],
    ]
    raw_or = excel_escribir(
        nombre="or.xlsx",
        hojas_ref=json.dumps([
            {"hoja": "T", "desde": "paso:1", "filtro": {"TIPO": ["A", "B"]}},
        ]),
        hojas_payload=json.dumps([{"nombre": "T", "filas": filas}]),
    )
    data_or = json.loads(raw_or)
    assert data_or["referencias"][0]["filas_entrada"] == 3
    assert data_or["referencias"][0]["filas_salida"] == 3

    raw_and = excel_escribir(
        nombre="and.xlsx",
        hojas_ref=json.dumps([
            {"hoja": "T", "desde": "paso:1", "filtro": {"TIPO": "A", "ESTADO": "ok"}},
        ]),
        hojas_payload=json.dumps([{"nombre": "T", "filas": filas}]),
    )
    data_and = json.loads(raw_and)
    assert data_and["referencias"][0]["filas_salida"] == 1
    content = base64.b64decode(data_and["_kiril_artifact"]["content_base64"])
    parsed = read_range(content, hoja="T")
    assert parsed["celdas"][1] == ["1", "A", "ok"]


def test_excel_escribir_filtro_63_activos(sandbox):
    from servers.utils_server import excel_escribir

    ids = [f"{6000 + i}" for i in range(63)]
    ps = _ps_duplicada(ids, ("SAREB S.A.", "Copia"), col_id="CODIGO_INMUEBLE_COMPLETO", col_grupo="SOCIEDAD")
    raw = excel_escribir(
        nombre="ps_63.xlsx",
        hojas_ref=json.dumps([
            {"hoja": "PS", "desde": "paso:9", "filtro": {"SOCIEDAD": "SAREB S.A."}},
        ]),
        hojas_payload=json.dumps([{"nombre": "PS", "filas": ps}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert data["referencias"][0]["filas_entrada"] == 126
    assert data["referencias"][0]["filas_salida"] == 63
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    parsed = read_range(content, hoja="PS", hasta="A64")
    assert parsed["filas_devueltas"] == 64
    assert [row[0] for row in parsed["celdas"][1:]] == ids


# Nombres de columna y literales de ejemplo (tubo de julio). La lógica no los conoce.
_TUBO_COLS = ["PROYECTO", "TIPO", "CLAVE1", "CLAVE2", "CLAVE3", "CLAVE4", "CODIGO", "VALOR"]
_TUBO_DERIVADAS = [
    {"nombre": "PROYECTO", "de": "CD_PROMOCION_PRNX"},
    {"nombre": "TIPO", "de": "COD_INMUEBLE_COMPLETO", "separar": "-", "parte": 1},
    {"nombre": "CLAVE1", "de": "COD_INMUEBLE_COMPLETO", "separar": "-", "parte": 2},
    {"nombre": "CLAVE2", "de": "COD_INMUEBLE_COMPLETO", "separar": "-", "parte": 3},
    {"nombre": "CLAVE3", "de": "COD_INMUEBLE_COMPLETO", "separar": "-", "parte": 4},
    {"nombre": "CLAVE4", "de": "COD_INMUEBLE_COMPLETO", "separar": "-", "parte": 5},
    {"nombre": "CODIGO", "constante": "999999"},
    {"nombre": "VALOR", "constante": "VAYS20260801"},
]


def _julio_codigos() -> list[str]:
    """63 códigos de ejemplo con la forma de julio (VI 54, PK 6, CH 2, SU 1)."""
    out = ["VI-000-042-928-588"]
    n = 1
    for tipo, count in (("VI", 53), ("PK", 6), ("CH", 2), ("SU", 1)):
        for _ in range(count):
            out.append(f"{tipo}-000-042-{n:03d}-{100 + n:03d}")
            n += 1
    assert len(out) == 63
    return out


def _julio_bucket() -> list[dict[str, str]]:
    return [
        {
            "COD_INMUEBLE_COMPLETO": codigo,
            "CD_PROMOCION_PRNX": "CD_PROMOCION_PRNX",
            "EXTRA": "x",
        }
        for codigo in _julio_codigos()
    ]


def _julio_tubo_esperado(bucket: list[dict[str, str]]) -> list[list[str]]:
    rows = [_TUBO_COLS]
    for row in bucket:
        partes = row["COD_INMUEBLE_COMPLETO"].split("-")
        rows.append([
            row["CD_PROMOCION_PRNX"],
            partes[0], partes[1], partes[2], partes[3], partes[4],
            "999999",
            "VAYS20260801",
        ])
    return rows


def test_apply_derivadas_three_forms_eight_columns():
    filas = [
        {"ORIGEN": "AB-01-99", "COPIA_DE": "ALFA", "RUIDO": "z"},
        {"ORIGEN": "CD-02-88", "COPIA_DE": "BETA", "RUIDO": "z"},
    ]
    derivadas = [
        {"nombre": "ALIAS", "de": "COPIA_DE"},
        {"nombre": "P1", "de": "ORIGEN", "separar": "-", "parte": 1},
        {"nombre": "P2", "de": "ORIGEN", "separar": "-", "parte": 2},
        {"nombre": "P3", "de": "ORIGEN", "separar": "-", "parte": 3},
        {"nombre": "FIJO", "constante": "K"},
    ]
    out = apply_derivadas(filas, derivadas)
    projected = project_filas(out, ["ALIAS", "P1", "P2", "P3", "FIJO"])
    assert projected == [
        ["ALIAS", "P1", "P2", "P3", "FIJO"],
        ["ALFA", "AB", "01", "99", "K"],
        ["BETA", "CD", "02", "88", "K"],
    ]


def test_apply_derivadas_de_missing_lists_available():
    filas = [{"COL_A": "1", "COL_B": "2"}]
    with pytest.raises(ValueError, match="columnas disponibles:") as exc:
        apply_derivadas(filas, [{"nombre": "X", "de": "NO_EXISTE"}])
    assert "NO_EXISTE" in str(exc.value)
    assert "COL_A" in str(exc.value)
    assert "COL_B" in str(exc.value)


def test_filtro_boolean_false_vs_falso_explica_cero_filas():
    """El bug del ciclo VAyS: filtro false → 'False'; el bucket trae 'Falso'."""
    filas = [
        {"CD_PROMOCION_PRNX": 9436, "RESERVADO": "Falso"},
        {"CD_PROMOCION_PRNX": 4799, "RESERVADO": "Falso"},
    ]
    kept = filter_filas(filas, {"RESERVADO": False})
    assert kept == []
    with pytest.raises(ValueError, match="no dejó filas") as exc:
        assert_filtro_dejo_filas(filas, kept, {"RESERVADO": False})
    msg = str(exc.value)
    assert "2 de entrada" in msg
    assert "0 de salida" in msg
    assert "Falso" in msg
    assert "False" in msg
    assert "CD_PROMOCION_PRNX" not in msg


def test_apply_derivadas_empty_after_filter_does_not_blame_column():
    with pytest.raises(ValueError, match="no hay filas") as exc:
        apply_derivadas([], [{"nombre": "PROYECTO", "de": "CD_PROMOCION_PRNX"}])
    assert "CD_PROMOCION_PRNX" not in str(exc.value)
    assert "filtro" in str(exc.value)


def test_excel_escribir_filtro_cero_filas_no_inventa_columna_faltante(sandbox):
    from servers.utils_server import excel_escribir

    filas = [
        ["CD_PROMOCION_PRNX", "RESERVADO"],
        [9436, "Falso"],
        [4799, "Falso"],
    ]
    raw = excel_escribir(
        nombre="tubo_vays.xlsx",
        hojas_ref=json.dumps([{
            "hoja": "Tubo",
            "desde": "paso:12",
            "filtro": {"RESERVADO": False},
            "derivadas": [{"nombre": "PROYECTO", "de": "CD_PROMOCION_PRNX"}],
            "columnas": ["PROYECTO"],
        }]),
        hojas_payload=json.dumps([{"nombre": "Tubo", "filas": filas}]),
    )
    data = json.loads(raw)
    assert data["ok"] is False
    assert "no dejó filas" in data["error"]
    assert "Falso" in data["error"]
    assert "columna «de» no presente" not in data["error"]


def test_excel_validar_libro_multihaja_con_plantilla_tubo_avisa():
    """Varias hojas y cabecera fuera de fila 1: el preset tubo no aplica a ese libro."""
    tabla = [["ID_ACTIVO_SAREB", "ESTRATEGIA"], [351568, "A12"]]
    content = write_workbook([
        {"nombre": "Perímetro", "filas": tabla, "cabecera_fila": 5},
        {"nombre": "Bucket", "filas": tabla, "cabecera_fila": 5},
        {"nombre": "PS", "filas": tabla, "cabecera_fila": 5},
    ])
    bad = validate_workbook(content, plantilla="tubo")
    assert bad["ok"] is False
    assert any("fila 1" in err for err in bad["errores"])
    assert any("varias hojas" in err or "tubo" in err.lower() for err in bad["errores"])


def test_apply_derivadas_parte_out_of_range_names_value():
    filas = [{"COD": "AA-BB"}]
    with pytest.raises(ValueError, match="AA-BB") as exc:
        apply_derivadas(
            filas,
            [{"nombre": "P3", "de": "COD", "separar": "-", "parte": 3}],
        )
    assert "parte 3" in str(exc.value)
    assert "fila 1" in str(exc.value)


def test_apply_derivadas_separator_absent_names_value():
    filas = [{"COD": "SINSEPARADOR"}]
    with pytest.raises(ValueError, match="SINSEPARADOR") as exc:
        apply_derivadas(
            filas,
            [{"nombre": "P1", "de": "COD", "separar": "-", "parte": 1}],
        )
    assert "no aparece el separador" in str(exc.value)


def test_apply_derivadas_name_collision():
    filas = [{"ID": "1", "OTRO": "2"}]
    with pytest.raises(ValueError, match="ya existe"):
        apply_derivadas(filas, [{"nombre": "ID", "de": "OTRO"}])


def test_apply_derivadas_none_is_identity():
    filas = [{"A": "1"}, {"A": "2"}]
    assert apply_derivadas(filas, None) == filas
    assert apply_derivadas(filas, []) == filas


def test_apply_derivadas_after_filter_before_columns():
    filas = [
        {"COD": "A-1", "GRUPO": "keep", "SKIP": "x"},
        {"COD": "B-2", "GRUPO": "drop", "SKIP": "x"},
    ]
    kept = filter_filas(filas, {"GRUPO": "keep"})
    derived = apply_derivadas(
        kept,
        [{"nombre": "PRE", "de": "COD", "separar": "-", "parte": 1}],
    )
    projected = project_filas(derived, ["PRE"])
    assert projected == [["PRE"], ["A"]]


def test_excel_escribir_derivadas_three_forms(sandbox):
    from servers.utils_server import excel_escribir

    filas = [
        ["ORIGEN", "COPIA_DE"],
        ["AB-01-99", "ALFA"],
        ["CD-02-88", "BETA"],
    ]
    raw = excel_escribir(
        nombre="derivadas.xlsx",
        hojas_ref=json.dumps([{
            "hoja": "T",
            "desde": "paso:4",
            "derivadas": [
                {"nombre": "ALIAS", "de": "COPIA_DE"},
                {"nombre": "P1", "de": "ORIGEN", "separar": "-", "parte": 1},
                {"nombre": "FIJO", "constante": "K"},
            ],
            "columnas": ["ALIAS", "P1", "FIJO"],
        }]),
        hojas_payload=json.dumps([{"nombre": "T", "filas": filas}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    ref = data["referencias"][0]
    assert ref["derivadas_n"] == 3
    assert ref["derivadas"][0] == {"nombre": "ALIAS", "de": "COPIA_DE"}
    dumped = json.dumps(data["referencias"])
    assert "AB-01-99" not in dumped
    assert "ALFA" not in dumped
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    parsed = read_range(content, hoja="T")
    assert parsed["celdas"] == [["ALIAS", "P1", "FIJO"], ["ALFA", "AB", "K"], ["BETA", "CD", "K"]]


def test_excel_escribir_sin_derivadas_igual_que_hoy(sandbox):
    from servers.utils_server import excel_escribir

    filas = [["A", "B"], ["1", "2"]]
    raw = excel_escribir(
        nombre="sin.xlsx",
        hojas_ref=json.dumps([{"hoja": "T", "desde": "paso:1"}]),
        hojas_payload=json.dumps([{"nombre": "T", "filas": filas}]),
    )
    data = json.loads(raw)
    assert "derivadas" not in data["referencias"][0]
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    assert read_range(content, hoja="T")["celdas"] == filas


def test_excel_escribir_respeta_derivadas_ya_aplicadas(sandbox):
    from servers.utils_server import excel_escribir

    filas = [["NUEVA"], ["v"]]
    raw = excel_escribir(
        nombre="ya.xlsx",
        hojas_ref=json.dumps([{
            "hoja": "T",
            "desde": "paso:1",
            "derivadas": [{"nombre": "NUEVA", "de": "ORIGEN"}],
            "derivadas_n": 1,
        }]),
        hojas_payload=json.dumps([{"nombre": "T", "filas": filas}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert data["referencias"][0]["derivadas_n"] == 1
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    assert read_range(content, hoja="T")["celdas"] == filas


def test_apply_derivadas_reproduce_tubo_julio():
    """Criterio 6: 63 filas × 8 columnas, celda a celda, a partir del bucket."""
    bucket = _julio_bucket()
    expected = _julio_tubo_esperado(bucket)
    derived = apply_derivadas(bucket, _TUBO_DERIVADAS)
    got = project_filas(derived, _TUBO_COLS)
    assert got[0] == _TUBO_COLS
    assert len(got) == 64
    assert got == expected
    assert got[1] == [
        "CD_PROMOCION_PRNX", "VI", "000", "042", "928", "588", "999999", "VAYS20260801",
    ]


def test_excel_escribir_tubo_julio_63(sandbox):
    from servers.utils_server import excel_escribir

    bucket = _julio_bucket()
    expected = _julio_tubo_esperado(bucket)
    header = list(bucket[0].keys())
    payload = [header] + [[row[k] for k in header] for row in bucket]
    raw = excel_escribir(
        nombre="tubo_julio.xlsx",
        hojas_ref=json.dumps([{
            "hoja": "Tubo",
            "desde": "paso:17",
            "derivadas": _TUBO_DERIVADAS,
            "columnas": _TUBO_COLS,
        }]),
        hojas_payload=json.dumps([{"nombre": "Tubo", "filas": payload}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    dumped = json.dumps(data)
    assert '"filas"' not in dumped or "referencias" in dumped
    assert "VI-000-042-928-588" not in json.dumps(data["referencias"])
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    parsed = read_range(content, hoja="Tubo")
    assert parsed["celdas"] == expected


def test_apply_sheet_layout_cabecera_fila_y_encabezado():
    table = [["ID", "NOM"], [1, "a"]]
    assert apply_sheet_layout(table) == table
    padded = apply_sheet_layout(table, cabecera_fila=5)
    assert padded[:4] == [[], [], [], []]
    assert padded[4:] == table
    with_block = apply_sheet_layout(
        table,
        cabecera_fila=5,
        encabezado=[["Particularidades"], ["Plazo:", "2026-10-01"]],
    )
    assert with_block[0] == ["Particularidades"]
    assert with_block[1] == ["Plazo:", "2026-10-01"]
    assert with_block[2] == []
    assert with_block[3] == []
    assert with_block[4:] == table
    dated = apply_sheet_layout(
        table,
        cabecera_fila=5,
        encabezado=[["Particularidades"], ["Plazo:", "2026-10-01"]],
        formato_fecha="DD/MM/YYYY",
    )
    assert dated[1] == ["Plazo:", date(2026, 10, 1)]
    with pytest.raises(ValueError, match="no caben"):
        apply_sheet_layout(table, cabecera_fila=2, encabezado=[["a"], ["b"], ["c"]])
    assert apply_sheet_layout(table, cabecera_fila="5")[4:] == table


def test_columnas_deben_conservar_derivadas():
    with pytest.raises(ValueError, match="PROYECTO"):
        assert_columnas_conservan_derivadas(
            ["CD_PROMOCION_PRNX", "COD_INMUEBLE_COMPLETO"],
            [{"nombre": "PROYECTO", "de": "CD_PROMOCION_PRNX"}, {"nombre": "CODIGO", "constante": "999999"}],
        )
    assert_columnas_conservan_derivadas(
        ["PROYECTO", "CODIGO"],
        [{"nombre": "PROYECTO", "de": "CD_PROMOCION_PRNX"}, {"nombre": "CODIGO", "constante": "999999"}],
    )


def test_excel_escribir_layout_y_derivadas_omitidas(sandbox):
    from servers.utils_server import excel_escribir

    raw = excel_escribir(
        nombre="trabajo.xlsx",
        hojas_json=json.dumps([{
            "nombre": "Bucket",
            "cabecera_fila": 5,
            "encabezado": [["Particularidades"], ["Plazo:", "2026-10-01"]],
            "filas": [["ID_SAREB", "RESERVADO"], [351568, "Falso"]],
        }]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    parsed = read_range(content, hoja="Bucket")
    assert parsed["celdas"][0][0] == "Particularidades"
    assert parsed["celdas"][4] == ["ID_SAREB", "RESERVADO"]
    assert parsed["celdas"][5][0] == 351568
    assert validate_workbook(content, plantilla="stock")["ok"] is True

    dropped = excel_escribir(
        nombre="tubo_mal.xlsx",
        hojas_ref=json.dumps([{
            "hoja": "Tubo",
            "desde": "paso:1",
            "columnas": ["CD_PROMOCION_PRNX", "COD_INMUEBLE_COMPLETO"],
            "derivadas": [
                {"nombre": "PROYECTO", "de": "CD_PROMOCION_PRNX"},
                {"nombre": "CODIGO", "constante": "999999"},
            ],
        }]),
        hojas_payload=json.dumps([{
            "nombre": "Tubo",
            "filas": [
                {"CD_PROMOCION_PRNX": 9787, "COD_INMUEBLE_COMPLETO": "VI-000-042-928-588"},
            ],
        }]),
    )
    bad = json.loads(dropped)
    assert bad["ok"] is False
    assert "derivadas" in bad["error"]


def test_utils_server_fs_recoger_zip_metadata(sandbox):
    from servers.utils_server import fs_recoger

    zpath = sandbox / "inbox" / "paquete.zip"
    zpath.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath, "w") as zf:
        zf.writestr("doc/a.txt", "hola")
    data = json.loads(fs_recoger("inbox/paquete.zip", key="paquete"))
    assert data["ok"] is True
    assert data["es_zip"] is True
    assert data["_kiril_artifact"]["custodiar"] is False
    assert data["_kiril_artifact"]["sha256"] == data["sha256"]


def test_derivada_mapa_traduce_y_no_estima():
    filas = [
        ["ID_SAREB", "DES_BUCKET_BALANCE"],
        ["1", "ALQUILADOS"],
        ["2", " OCUPADOS VULNERABLES "],
    ]
    mapa = {"ALQUILADOS": "Alquilado", "OCUPADOS VULNERABLES": "Ocupados"}
    out = apply_derivadas(filas, [{"nombre": "Estado Posesorio", "de": "DES_BUCKET_BALANCE", "mapa": mapa}])
    assert [r[-1] for r in out[1:]] == ["Alquilado", "Ocupados"]
    with pytest.raises(ValueError, match="no tiene traducción") as exc:
        apply_derivadas(filas + [["3", "DESCONOCIDO"]], [{"nombre": "EP", "de": "DES_BUCKET_BALANCE", "mapa": mapa}])
    assert "'DESCONOCIDO'" in str(exc.value)


def test_derivada_mapa_no_se_combina_con_separar():
    with pytest.raises(ValueError, match="mapa no se combina"):
        apply_derivadas([{"A": "x"}], [{"nombre": "B", "de": "A", "mapa": {"x": 1}, "separar": "-", "parte": 1}])


def test_project_filas_cabecera_repetida_usa_la_primera():
    filas = [["ID", "EST", None, "ID", "EST"], [1, "A12", None, 9, None]]
    assert project_filas(filas, ["ID", "EST"]) == [["ID", "EST"], [1, "A12"]]


def test_encabezado_sin_formato_fecha_deja_iso_en_texto():
    from openpyxl import load_workbook as _lw
    from shared.excel_utils import write_workbook as _ww
    data = _ww([{
        "nombre": "Stock",
        "filas": [["ID"], [1]],
        "cabecera_fila": 5,
        "encabezado": [["Particularidades"], ["Plazo:", "2026-07-14"]],
    }])
    ws = _lw(io.BytesIO(data)).active
    assert ws["B2"].value == "2026-07-14"
    assert ws["B2"].number_format == "General"
    assert ws["A5"].value == "ID"


def test_encabezado_formato_fecha_opt_in_pinta_fecha_excel():
    from openpyxl import load_workbook as _lw
    from shared.excel_utils import write_workbook as _ww
    data = _ww([{
        "nombre": "Stock",
        "filas": [["ID"], [1]],
        "cabecera_fila": 5,
        "encabezado": [["Particularidades"], ["Plazo:", "2026-07-14"]],
        "formato_fecha": "DD/MM/YYYY",
    }])
    ws = _lw(io.BytesIO(data)).active
    assert ws["B2"].value.date() == date(2026, 7, 14)
    assert ws["B2"].number_format == "DD/MM/YYYY"
    assert ws["A5"].value == "ID"


def test_formato_fecha_invalido():
    from shared.excel_utils import _as_formato_fecha
    with pytest.raises(ValueError, match="formato Excel"):
        _as_formato_fecha({"DD/MM/YYYY": True})


FIXTURES = Path(__file__).resolve().parent / "fixtures" / "plantillas"


def _styled_blank_template() -> bytes:
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Datos"
    ws["A1"] = "TITULO"
    ws["A1"].font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor="4472C4")
    ws["A1"].alignment = Alignment(horizontal="center")
    ws["A2"] = "COL"
    ws["B2"] = "CLAVE"
    ws["B2"].number_format = "@"
    ws["A3"] = None
    ws["B3"] = None
    ws["B3"].number_format = "@"
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 12
    ws.auto_filter.ref = "A2:B3"
    extra = wb.create_sheet("Sobra")
    extra["A1"] = "no-debe-salir"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_cap_hojas_conserva_layout_cabecera():
    hojas = [{
        "nombre": "A",
        "filas": [["h"], [1]],
        "cabecera_fila": 5,
        "encabezado": [["T"]],
    }]
    out, _meta = cap_hojas(hojas)
    assert out[0]["cabecera_fila"] is None
    assert out[0]["layout_cabecera"] == 5
    assert out[0]["filas"][0][0] == "T"
    assert out[0]["filas"][4] == ["h"]


def test_write_workbook_plantilla_conserva_estilo_y_limpia_resto():
    from openpyxl import load_workbook as _lw

    plantilla = _styled_blank_template()
    content = write_workbook(
        [{
            "nombre": "Datos",
            "cabecera_fila": 2,
            "encabezado": [["TITULO"]],
            "filas": [["COL", "CLAVE"], ["x", "000"], ["y", "042"]],
        }],
        plantilla=plantilla,
    )
    wb = _lw(io.BytesIO(content))
    assert wb.sheetnames == ["Datos"]
    ws = wb["Datos"]
    assert ws["A1"].value == "TITULO"
    assert ws["A1"].font.bold is True
    assert ws["A1"].fill.patternType == "solid"
    assert ws["B2"].number_format == "@"
    assert ws["B3"].value == "000"
    assert ws["B3"].number_format == "@"
    assert ws["B4"].value == "042"
    assert ws["B4"].number_format == "@"
    assert ws.max_row == 4
    assert ws.max_column == 2
    assert ws.column_dimensions["A"].width == 18
    assert ws.auto_filter.ref == "A2:B4"


def test_write_workbook_plantilla_tubo_formato_clave(sandbox):
    from openpyxl import load_workbook as _lw

    plantilla = (FIXTURES / "tubo.xlsx").read_bytes()
    content = write_workbook(
        [{
            "nombre": "Hoja1",
            "filas": [
                ["PROYECTO", "TIPO", "CLAVE1", "CLAVE2", "CLAVE3", "CLAVE4", "CODIGO", "VALOR"],
                [9787, "VI", "000", "042", "928", "588", 999999, "VAYS20260801"],
                [8917, "VI", "000", "042", "928", "338", 999999, "VAYS20260801"],
            ],
        }],
        plantilla=plantilla,
    )
    ws = _lw(io.BytesIO(content))["Hoja1"]
    assert ws["C1"].number_format == "@"
    assert ws["C2"].value == "000"
    assert ws["C2"].number_format == "@"
    assert ws["C3"].number_format == "@"
    assert ws["G2"].number_format == "000"
    assert ws["G3"].number_format == "000"
    assert ws.max_row == 3
    assert ws.auto_filter.ref == "A1:H3"


def test_write_workbook_plantilla_tres_pestanas_cabecera(sandbox):
    from openpyxl import load_workbook as _lw

    plantilla = (FIXTURES / "tres_pestanas.xlsx").read_bytes()
    content = write_workbook(
        [{
            "nombre": "Perímetro",
            "cabecera_fila": 5,
            "encabezado": [["Particularidades"], ["Plazo:", "2026-07-14"]],
            "formato_fecha": "DD/MM/YYYY",
            "filas": [["ID_ACTIVO_SAREB", "DES_SERVICER_COMERCIAL", "ESTRATEGIA"], [1, "Serv", "A12"]],
        }],
        plantilla=plantilla,
    )
    wb = _lw(io.BytesIO(content))
    assert wb.sheetnames == ["Perímetro"]
    ws = wb["Perímetro"]
    assert ws["A1"].value == "Particularidades"
    assert ws["A1"].font.bold is True
    assert ws["A1"].fill.patternType == "solid"
    assert ws["A5"].value == "ID_ACTIVO_SAREB"
    assert ws["A5"].font.bold is True
    assert ws["A5"].fill.patternType == "solid"
    assert ws["A6"].value == 1
    assert ws.max_column == 3
    assert ws.max_row == 6
    assert ws["B2"].number_format == "DD/MM/YYYY"


def test_write_workbook_plantilla_stock_cabecera(sandbox):
    from openpyxl import load_workbook as _lw

    plantilla = (FIXTURES / "stock.xlsx").read_bytes()
    content = write_workbook(
        [{
            "nombre": "Stock",
            "cabecera_fila": 5,
            "encabezado": [["Particularidades"], ["Plazo:", "2026-07-14"]],
            "formato_fecha": "DD/MM/YYYY",
            "filas": [[
                "ID_SAREB", "DES_SERVICER_COMERCIAL", "ESTRATEGIA",
                "DES_BUCKET_BALANCE", "DES_SUBBUCKET_BALANCE", "COD_CONTRATO",
                "Activos_contrato", "activos_asociados_pendiente_incluir",
                "RESERVADO", "Deuda_contrato", "Estado Posesorio",
            ], [1, "Serv", "A12", "ALQUILADOS", "PRECARIOS", "1", 1, None, False, "No", "Alquilado"]],
        }],
        plantilla=plantilla,
    )
    ws = _lw(io.BytesIO(content))["Stock"]
    assert ws["A5"].font.bold is True
    assert ws["A5"].fill.patternType == "solid"
    assert ws["D5"].fill.patternType == "solid"
    assert ws["K6"].value == "Alquilado"
    assert ws.max_column == 11
    assert ws.auto_filter.ref == "A5:K6"


def test_excel_escribir_con_plantilla_base64(sandbox):
    from servers.utils_server import excel_escribir

    plantilla = base64.b64encode(_styled_blank_template()).decode("ascii")
    raw = excel_escribir(
        nombre="salida.xlsx",
        hojas_json=json.dumps([{
            "nombre": "Datos",
            "cabecera_fila": 2,
            "encabezado": [["TITULO"]],
            "filas": [["COL", "CLAVE"], ["a", "000"]],
        }]),
        plantilla_base64=plantilla,
    )
    data = json.loads(raw)
    assert data["ok"] is True
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    from openpyxl import load_workbook as _lw
    ws = _lw(io.BytesIO(content))["Datos"]
    assert ws["A1"].fill.patternType == "solid"
    assert ws["B3"].number_format == "@"


def test_excel_escribir_plantilla_file_id_sin_hidratar(sandbox):
    from servers.utils_server import excel_escribir

    raw = excel_escribir(
        nombre="salida.xlsx",
        hojas_json=json.dumps([{"nombre": "A", "filas": [["h"], [1]]}]),
        plantilla_file_id="f-plantilla",
    )
    data = json.loads(raw)
    assert data["ok"] is False
    assert "hidratado" in data["error"]


def _one_sheet_styled_template() -> bytes:
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Hoja1"
    ws["A1"] = "COL"
    ws["A1"].font = Font(bold=True)
    ws["A1"].fill = PatternFill("solid", fgColor="4472C4")
    ws["B1"] = "CLAVE"
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 12
    ws.auto_filter.ref = "A1:B1"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_excel_escribir_plantilla_tres_hojas_nombre_ajeno_falla(sandbox):
    from servers.utils_server import excel_escribir

    plantilla = base64.b64encode((FIXTURES / "tres_pestanas.xlsx").read_bytes()).decode("ascii")
    raw = excel_escribir(
        nombre="tubo_vays.xlsx",
        hojas_json=json.dumps([{"nombre": "Tubo", "filas": [["h"], [1]]}]),
        plantilla_base64=plantilla,
    )
    data = json.loads(raw)
    assert data["ok"] is False
    assert "_kiril_artifact" not in data
    assert "Tubo" in data["error"]
    assert "plantilla_file_id" in data["error"]
    assert "Perímetro" in data["error"] or "Perimetro" in data["error"]


def test_excel_escribir_plantilla_unica_renombra_y_conserva_formato(sandbox):
    from servers.utils_server import excel_escribir

    plantilla = base64.b64encode(_one_sheet_styled_template()).decode("ascii")
    raw = excel_escribir(
        nombre="tubo.xlsx",
        hojas_json=json.dumps([{"nombre": "Tubo", "filas": [["COL", "CLAVE"], ["a", "000"]]}]),
        plantilla_base64=plantilla,
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert data["plantilla"]["aplicada"] is True
    assert data["plantilla"]["resoluciones"] == [{"hoja": "Tubo", "plantilla_hoja": "unica"}]
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    from openpyxl import load_workbook as _lw
    wb = _lw(io.BytesIO(content))
    assert wb.sheetnames == ["Tubo"]
    ws = wb["Tubo"]
    assert ws.column_dimensions["A"].width == 18
    assert ws.auto_filter.ref == "A1:B2"
    assert ws["A1"].fill.patternType == "solid"


def test_excel_escribir_plantilla_tres_hojas_exactas(sandbox):
    from servers.utils_server import excel_escribir

    plantilla = base64.b64encode((FIXTURES / "tres_pestanas.xlsx").read_bytes()).decode("ascii")
    raw = excel_escribir(
        nombre="trabajo.xlsx",
        hojas_json=json.dumps([
            {"nombre": "Perímetro", "filas": [["h"], [1]]},
            {"nombre": "Bucket", "filas": [["h"], [2]]},
            {"nombre": "PS", "filas": [["h"], [3]]},
        ]),
        plantilla_base64=plantilla,
    )
    data = json.loads(raw)
    assert data["ok"] is True
    hows = [item["plantilla_hoja"] for item in data["plantilla"]["resoluciones"]]
    assert hows == ["exacta", "exacta", "exacta"]
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    from openpyxl import load_workbook as _lw
    assert _lw(io.BytesIO(content)).sheetnames == ["Perímetro", "Bucket", "PS"]


def test_excel_escribir_sin_plantilla_sigue_creando_hojas(sandbox):
    from servers.utils_server import excel_escribir

    raw = excel_escribir(
        nombre="blanco.xlsx",
        hojas_json=json.dumps([{"nombre": "Tubo", "filas": [["h"], [1]]}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert "plantilla" not in data
    content = base64.b64decode(data["_kiril_artifact"]["content_base64"])
    from openpyxl import load_workbook as _lw
    assert _lw(io.BytesIO(content)).sheetnames == ["Tubo"]


def test_excel_escribir_aviso_si_sanea_el_nombre(sandbox):
    from servers.utils_server import excel_escribir

    raw = excel_escribir(
        nombre="01/09/2026_AA_STOCK.xlsx",
        hojas_json=json.dumps([{"nombre": "Stock", "filas": [["h"], [1]]}]),
    )
    data = json.loads(raw)
    assert data["ok"] is True
    assert data["nombre"] == "2026_AA_STOCK.xlsx"
    assert "01/09/2026_AA_STOCK.xlsx" in data["aviso"]
    assert "2026_AA_STOCK.xlsx" in data["aviso"]


def test_fs_renombrar_avisa_si_sanea_el_nombre(sandbox):
    from servers.utils_server import fs_renombrar

    write_bytes("work/origen.txt", b"hola", allow_deposito=False)
    raw = fs_renombrar("work/origen.txt", "work/01/09/2026_AA.txt")
    data = json.loads(raw)
    assert data["ok"] is True
    assert data["nombre"] == "2026_AA.txt"
    assert "aviso" in data
    assert "2026_AA.txt" in data["aviso"]
