"""Validación de IDs y queries DE-VAYS (sin SQL real)."""
from __future__ import annotations

import base64
import io
import re
import sys
from datetime import date, datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.excel_utils import read_range
from shared.prinex import sql_like_patterns
from shared.sql_ids import IdListError, in_placeholders, parse_id_list, require_identifier, sql_ident, validate_ids
from shared.queries import sareb

_FOTOS_AL_DIA = {
    "balance": datetime(2026, 9, 3, 10, 35, 22),
    "alquileres": datetime(2026, 9, 3, 10, 35, 9),
    "tscd": datetime(2026, 9, 3, 10, 37, 10),
}


def test_parse_id_list_comma_and_json():
    assert parse_id_list("261939, 16226") == ["261939", "16226"]
    assert parse_id_list('["CH-000-042-043-722", "CH-000-042-043-724"]') == [
        "CH-000-042-043-722",
        "CH-000-042-043-724",
    ]
    assert parse_id_list(["261939", "261939", "16226"]) == ["261939", "261939", "16226"]


def test_datos_basicos_identificador_vacio_es_error(monkeypatch):
    def _fail(*_args, **_kwargs):
        raise AssertionError("no se debe consultar SQL con identificador vacío")

    monkeypatch.setattr(sareb, "database_accessible", _fail)
    monkeypatch.setattr(sareb, "fetch_all", _fail)
    out = sareb.datos_basicos_inmueble("")
    assert out["ok"] is False
    assert out["error"]
    assert out["total"] == 0
    assert "vacío" in out["error"] or "vacía" in out["error"]


def test_query_bucket_identificador_vacio_es_error(monkeypatch):
    def _fail(*_args, **_kwargs):
        raise AssertionError("no se debe consultar SQL con identificador vacío")

    monkeypatch.setattr(sareb, "database_accessible", _fail)
    monkeypatch.setattr(sareb, "fetch_all", _fail)
    out = sareb.query_bucket_vays("")
    assert out["ok"] is False
    assert out["error"]
    assert out["total"] == 0


def test_validate_sareb_rejects_injection_and_empty():
    with pytest.raises(IdListError, match="vacía"):
        validate_ids("", "sareb")
    with pytest.raises(IdListError, match="no válidos"):
        validate_ids("261939; DROP TABLE x", "sareb")
    with pytest.raises(IdListError, match="no válidos"):
        validate_ids("1 OR 1=1", "sareb")
    assert validate_ids("261939,16226", "sareb") == ["261939", "16226"]


def test_validate_codigo_inmueble():
    assert validate_ids("CH-000-042-043-722", "codigo_inmueble") == ["CH-000-042-043-722"]
    assert validate_ids("CH-1", "codigo_inmueble") == ["CH-1"]
    with pytest.raises(IdListError):
        validate_ids("CH-000-042-043-722' OR 1=1--", "codigo_inmueble")
    with pytest.raises(IdListError, match=r"PENDIENTE_BUCKET"):
        validate_ids("<PENDIENTE_BUCKET>", "codigo_inmueble")
    try:
        validate_ids("<PENDIENTE_BUCKET>", "codigo_inmueble")
    except IdListError as exc:
        assert "«‹PENDIENTE_BUCKET›»" in str(exc)
        assert str(exc).rstrip().endswith("»")


def test_validate_ids_rejects_published_example_markers():
    from shared.published_examples import EXAMPLE_CODE_FORMAT, EXAMPLE_CODE_PREFIX

    with pytest.raises(IdListError, match=re.escape(EXAMPLE_CODE_FORMAT)):
        validate_ids(EXAMPLE_CODE_FORMAT, "codigo_inmueble")
    with pytest.raises(IdListError, match=rf"«{re.escape(EXAMPLE_CODE_PREFIX)}»"):
        validate_ids(EXAMPLE_CODE_PREFIX, "codigo_inmueble")
    with pytest.raises(IdListError, match="ejemplo"):
        validate_ids(f"CH-000-042-043-722,{EXAMPLE_CODE_FORMAT}", "codigo_inmueble")
    with pytest.raises(IdListError, match="ejemplo"):
        require_identifier(EXAMPLE_CODE_FORMAT, "codigo_inmueble")
    assert validate_ids("CH-000-042-043-722", "codigo_inmueble") == ["CH-000-042-043-722"]


def test_require_identifier_and_sql_like_reject_empty():
    with pytest.raises(IdListError, match="vacío"):
        require_identifier("")
    with pytest.raises(IdListError, match="vacío"):
        require_identifier("   ")
    with pytest.raises(IdListError, match="vacío"):
        sql_like_patterns("")


def test_in_placeholders_and_ident():
    assert in_placeholders(3) == "?,?,?"
    assert sql_ident("ALSPM_OTHERS") == "[ALSPM_OTHERS]"
    with pytest.raises(IdListError):
        sql_ident("ALSPM_OTHERS]; DROP TABLE x;--")


def test_query_bucket_vays_fail_closed_no_sql(monkeypatch):
    def _fail(*_args, **_kwargs):
        raise AssertionError("no se debe consultar SQL con IDs inválidos")

    monkeypatch.setattr(sareb, "database_accessible", _fail)
    monkeypatch.setattr(sareb, "fetch_all", _fail)
    monkeypatch.setattr(sareb, "fetch_one", _fail)
    out = sareb.query_bucket_vays("1; DROP TABLE x")
    assert out["error"]
    assert out["filas"] == []


def test_query_bucket_vays_parameterized(monkeypatch):
    captured: dict = {}

    monkeypatch.setattr(sareb, "database_accessible", lambda _name: True)
    monkeypatch.setattr(sareb, "table_exists", lambda *_args: True)
    monkeypatch.setattr(sareb, "_now", lambda: datetime(2026, 9, 3, 12, 0, 0))
    monkeypatch.setattr(sareb, "fetch_one", lambda *_args, **_kwargs: dict(_FOTOS_AL_DIA))

    def _fake_fetch(database, sql, params=()):
        captured["database"] = database
        captured["sql"] = sql
        captured["params"] = params
        return [{"ID_SAREB": "261939", "ID_PRINEX": "AP-1", "COD_INMUEBLE_COMPLETO": "CH-000-042-043-722"}]

    monkeypatch.setattr(sareb, "fetch_all", _fake_fetch)
    out = sareb.query_bucket_vays("261939, 16226")
    assert captured["database"] == "ALSPM_OTHERS"
    assert out["source"] == "ALSPM_OTHERS.dbo"
    compact = "".join(captured["sql"].split())
    assert "IN(?,?)" in compact
    assert captured["params"] == ("261939", "16226")
    assert "261939" not in captured["sql"]
    assert "16226" not in captured["sql"]
    assert "REPORTING_SAREB" not in captured["sql"]
    assert "EDWH" not in captured["sql"]
    assert "[ALSPM_OTHERS].[dbo].[REP_REO_BALANCE_DAY]" in captured["sql"]
    assert "[ALSPM_OTHERS].[dbo].[REP_REO_ALQUILERES_DAY]" in captured["sql"]
    assert "[ALSPM_OTHERS].[dbo].[TSCD_CODIGOS_PROPIOS]" in captured["sql"]
    assert compact.count("MAX([DT_CARGA])") >= 3
    assert "PK_PRINEX_FUENTE='ANTICIPA'" in compact
    assert "DT_VIGENCIA_FIN='9999-12-31'" in compact
    assert out["total"] == 1
    assert out["sin_resultado"] == ["16226"]
    assert out["fotos"]["tscd"] == "2026-09-03 10:37:10"
    assert out["warning"] is None
    assert "ID_PRINEX" in out["filas"][0]


def test_query_bucket_vays_foto_stale(monkeypatch):
    monkeypatch.setattr(sareb, "database_accessible", lambda _name: True)
    monkeypatch.setattr(sareb, "table_exists", lambda *_args: True)
    monkeypatch.setattr(sareb, "_now", lambda: datetime(2026, 9, 4, 0, 0, 0))
    monkeypatch.setattr(
        sareb,
        "fetch_one",
        lambda *_args, **_kwargs: {
            "balance": datetime(2026, 9, 2, 10, 35, 22),
            "alquileres": datetime(2026, 9, 2, 10, 35, 9),
            "tscd": datetime(2026, 9, 3, 10, 37, 10),
        },
    )
    monkeypatch.setattr(sareb, "fetch_all", lambda *_args, **_kwargs: [{"ID_SAREB": "261939"}])
    out = sareb.query_bucket_vays("261939")
    assert out["warning"]
    assert "balance" in out["warning"]
    assert "alquileres" in out["warning"]
    assert "tscd" not in out["warning"]
    assert out["message"] == out["warning"]


def test_foto_warning_sin_carga():
    warning = sareb._foto_warning(
        {"balance": None, "alquileres": datetime(2026, 9, 3, 10, 35), "tscd": datetime(2026, 9, 3, 10, 37)},
        now=datetime(2026, 9, 3, 12, 0, 0),
    )
    assert warning
    assert "balance (sin carga)" in warning


def test_datos_basicos_parameterized(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(sareb, "database_accessible", lambda _name: True)
    monkeypatch.setattr(sareb, "table_exists", lambda *_args: True)

    def _fake_fetch(database, sql, params=()):
        captured["database"] = database
        captured["sql"] = sql
        captured["params"] = params
        return [{"CODIGO_INMUEBLE_COMPLETO": "CH-000-042-043-722", "nombre": "Ana"}]

    monkeypatch.setattr(sareb, "fetch_all", _fake_fetch)
    out = sareb.datos_basicos_inmueble("CH-000-042-043-722, CH-000-042-043-724")
    assert captured["database"] == "ALSPM_OTHERS"
    assert "[qprnx].[DATOS_BASICOS_INMUEBLES]" in captured["sql"]
    assert captured["params"] == ("CH-000-042-043-722", "CH-000-042-043-724")
    assert "CH-000-042-043-722" not in captured["sql"]
    assert out["filas"][0]["nombre"] == "[dato personal]"
    assert out["sin_resultado"] == ["CH-000-042-043-724"]


def _fake_fotos_y_conteo(fotos: dict, n: int = 45819, con_contrato: int = 10):
    def _fetch_one(_database, sql, params=()):
        compact = "".join(sql.split())
        if "AScon_contrato" in compact or "AS con_contrato" in sql:
            return {"con_contrato": con_contrato}
        if "COUNT(*)" in compact:
            return {"n": n}
        return dict(fotos)

    return _fetch_one


def test_muestra_bucket_tope_duro_sin_base():
    assert sareb._limite_muestra(500) == 25
    assert sareb._limite_muestra(26) == 25
    assert sareb._limite_muestra(5) == 5
    assert sareb._limite_muestra(None) == 5
    assert sareb.MUESTRA_BUCKET_LIMITE_MAX == 25


def _compact_sql(sql: str) -> str:
    return "".join(sql.split())


def _is_ids_sql(sql: str) -> bool:
    compact = _compact_sql(sql)
    return "TOP(" in compact and "ORDERBY" in compact and "ASID_PRINEX" not in compact


def test_muestra_bucket_vays_tope_y_default(monkeypatch):
    captured: list[tuple[str, tuple]] = []
    monkeypatch.setattr(sareb, "database_accessible", lambda _name: True)
    monkeypatch.setattr(sareb, "table_exists", lambda *_args: True)
    monkeypatch.setattr(sareb, "fetch_one", _fake_fotos_y_conteo(_FOTOS_AL_DIA, n=45819))

    def _fake_fetch(database, sql, params=()):
        captured.append((sql, params))
        return [{"ID_SAREB": "88001", "ID_PRINEX": "AP-1"}]

    monkeypatch.setattr(sareb, "fetch_all", _fake_fetch)

    out = sareb.muestra_bucket_vays(500)
    assert out["ok"] is True
    assert out["limite_aplicado"] == 25
    assert out["n_disponibles"] == 45819
    assert out["source"] == "ALSPM_OTHERS.dbo"
    assert out["foto"] == "2026-09-03 10:35:22"
    ids_sql, ids_params = captured[0]
    detail_sql, detail_params = captured[1]
    compact_ids = _compact_sql(ids_sql)
    compact_detail = _compact_sql(detail_sql)
    assert _is_ids_sql(ids_sql)
    assert "TOP(25)" in compact_ids
    assert "ORDERBYNEWID()" in compact_ids
    assert "ID_SAREB]IN" not in compact_ids
    assert "REP_REO_ALQUILERES_DAY" not in ids_sql
    assert ids_params == ()
    assert "IN(?)" in compact_detail
    assert "REP_REO_ALQUILERES_DAY" in detail_sql
    assert "ORDERBY" not in compact_detail
    assert detail_params == ("88001",)
    assert "REPORTING_SAREB" not in ids_sql

    captured.clear()
    out_default = sareb.muestra_bucket_vays()
    compact_default = _compact_sql(captured[0][0])
    assert out_default["limite_aplicado"] == 5
    assert "TOP(5)" in compact_default
    assert "ORDERBYNEWID()" in compact_default


def test_muestra_ids_cruzan_query_bucket_vays(monkeypatch):
    filas = [
        {
            "ID_SAREB": "88001",
            "ID_PRINEX": "AP-88",
            "COD_INMUEBLE_COMPLETO": "CH-000-042-088-001",
            "DES_BUCKET_BALANCE": "ALQUILADOS",
        },
        {
            "ID_SAREB": "88002",
            "ID_PRINEX": "AP-89",
            "COD_INMUEBLE_COMPLETO": "CH-000-042-088-002",
            "DES_BUCKET_BALANCE": "ALQUILADOS",
        },
    ]
    captured: list[str] = []

    monkeypatch.setattr(sareb, "database_accessible", lambda _name: True)
    monkeypatch.setattr(sareb, "table_exists", lambda *_args: True)
    monkeypatch.setattr(sareb, "_now", lambda: datetime(2026, 9, 3, 12, 0, 0))
    monkeypatch.setattr(sareb, "fetch_one", _fake_fotos_y_conteo(_FOTOS_AL_DIA, n=45819))

    def _fake_fetch(database, sql, params=()):
        captured.append(sql)
        compact = "".join(sql.split())
        if "ID_SAREB]IN" in compact.replace(" ", ""):
            wanted = {str(value) for value in params}
            return [row for row in filas if row["ID_SAREB"] in wanted]
        return list(filas)

    monkeypatch.setattr(sareb, "fetch_all", _fake_fetch)

    muestra = sareb.muestra_bucket_vays(limite=2)
    assert muestra["ok"] is True
    assert len(muestra["filas"]) == 2
    ids = [row["ID_SAREB"] for row in muestra["filas"]]
    bucket = sareb.query_bucket_vays(",".join(ids))
    assert bucket["filas"] == muestra["filas"]
    assert bucket["sin_resultado"] == []
    assert bucket["total"] == 2

    compact_ids = _compact_sql(captured[0])
    compact_detalle = _compact_sql(captured[1])
    compact_query = _compact_sql(captured[2])
    assert "TOP(2)" in compact_ids
    assert "ORDERBYNEWID()" in compact_ids
    assert "REP_REO_ALQUILERES_DAY" not in captured[0]
    assert "IN(?,?)" in compact_detalle
    assert "IN(?,?)" in compact_query
    assert "ORDERBY" not in compact_query
    for marker in (
        "PK_PRINEX_FUENTE='ANTICIPA'",
        "DT_VIGENCIA_FIN='9999-12-31'",
        "[ALSPM_OTHERS].[dbo].[REP_REO_BALANCE_DAY]",
        "ASID_PRINEX",
        "ASRESERVADO",
        "ASDS_VAYS",
    ):
        assert marker in compact_detalle
        assert marker in compact_query
    assert "ASID_PRINEX" not in compact_ids


def _patch_bucket(monkeypatch, fetch_all):
    monkeypatch.setattr(sareb, "database_accessible", lambda _name: True)
    monkeypatch.setattr(sareb, "table_exists", lambda *_args: True)
    monkeypatch.setattr(sareb, "_now", lambda: datetime(2026, 9, 4, 12, 0, 0))
    monkeypatch.setattr(sareb, "fetch_one", _fake_fotos_y_conteo(_FOTOS_AL_DIA, n=45819))
    monkeypatch.setattr(sareb, "fetch_all", fetch_all)


def test_muestra_orden_id_no_interpola(monkeypatch):
    captured: list[str] = []

    def _fake_fetch(_database, sql, params=()):
        captured.append(sql)
        return [{"ID_SAREB": "88001"}]

    _patch_bucket(monkeypatch, _fake_fetch)
    sareb.muestra_bucket_vays(limite=3, orden="id")
    compact = _compact_sql(captured[0])
    assert "ORDERBYBALANCE.[ID_SAREB]" in compact
    assert "NEWID" not in compact

    captured.clear()
    sareb.muestra_bucket_vays(limite=3, orden="NEWID(); DROP TABLE x")
    compact_evil = _compact_sql(captured[0])
    assert "ORDERBYNEWID()" in compact_evil
    assert "DROP" not in captured[0]


def test_muestra_filtros_parametrizados_sin_inyeccion(monkeypatch):
    captured: list[tuple[str, tuple]] = []
    evil = "ALQUILADOS' OR 1=1--"

    def _fake_fetch(_database, sql, params=()):
        captured.append((sql, params))
        return [{"ID_SAREB": "88001", "ID_PRINEX": "AP-1", "RESERVADO": "Falso"}]

    _patch_bucket(monkeypatch, _fake_fetch)
    out = sareb.muestra_bucket_vays(
        limite=5,
        bucket=evil,
        con_prinex=True,
        reservado=False,
    )
    ids_sql, ids_params = captured[0]
    compact = _compact_sql(ids_sql)
    assert out["ok"] is True
    assert evil not in ids_sql
    assert ids_params == (evil,)
    assert "DES_BUCKET_BALANCE]=?" in compact
    assert "PK_ID_ACTIVO_PRINEX]ISNOTNULL" in compact
    assert "IND_RESERVADO]='0'" in compact
    assert "ORDERBYNEWID()" in compact
    assert "TSCD_CODIGOS_PROPIOS" in ids_sql
    assert captured[1][1] == ("88001",)


def test_muestra_con_prinex_y_reservado_filtran_where(monkeypatch):
    captured: list[str] = []

    def _fake_fetch(_database, sql, params=()):
        captured.append(sql)
        return [
            {
                "ID_SAREB": "99001",
                "ID_PRINEX": "AP-99",
                "RESERVADO": "Verdadero",
                "DES_BUCKET_BALANCE": "ALQUILADOS",
            }
        ]

    _patch_bucket(monkeypatch, _fake_fetch)
    out = sareb.muestra_bucket_vays(con_prinex=True, reservado=True)
    compact = _compact_sql(captured[0])
    assert out["filas"][0]["ID_PRINEX"] is not None
    assert out["filas"][0]["RESERVADO"] == "Verdadero"
    assert "PK_ID_ACTIVO_PRINEX]ISNOTNULL" in compact
    assert "IND_RESERVADO]ISNULLORBALANCE.[IND_RESERVADO]<>'0'" in compact
    assert "TSCD_CODIGOS_PROPIOS" in captured[0]
    assert "REP_REO_ALQUILERES_DAY" not in captured[0]


def test_muestra_filtrada_cruza_query_bucket_vays(monkeypatch):
    filas = [
        {
            "ID_SAREB": "88001",
            "ID_PRINEX": "AP-88",
            "COD_INMUEBLE_COMPLETO": "CH-000-042-088-001",
            "DES_BUCKET_BALANCE": "ALQUILADOS",
            "RESERVADO": "Falso",
        },
        {
            "ID_SAREB": "88002",
            "ID_PRINEX": "AP-89",
            "COD_INMUEBLE_COMPLETO": "CH-000-042-088-002",
            "DES_BUCKET_BALANCE": "ALQUILADOS",
            "RESERVADO": "Verdadero",
        },
        {
            "ID_SAREB": "77001",
            "ID_PRINEX": None,
            "COD_INMUEBLE_COMPLETO": "CH-000-042-077-001",
            "DES_BUCKET_BALANCE": "DONADO SEPES",
            "RESERVADO": "Falso",
        },
    ]
    captured: list[tuple[str, tuple]] = []

    def _fake_fetch(_database, sql, params=()):
        captured.append((sql, params))
        compact = "".join(sql.split())
        chosen = list(filas)
        if "DES_BUCKET_BALANCE]=?" in compact and params:
            chosen = [row for row in chosen if row["DES_BUCKET_BALANCE"] == params[0]]
        if "PK_ID_ACTIVO_PRINEX]ISNOTNULL" in compact:
            chosen = [row for row in chosen if row["ID_PRINEX"] is not None]
        if "ID_SAREB]IN" in compact:
            wanted = {str(value) for value in params}
            chosen = [row for row in chosen if row["ID_SAREB"] in wanted]
        return chosen

    _patch_bucket(monkeypatch, _fake_fetch)
    muestra = sareb.muestra_bucket_vays(limite=10, bucket="ALQUILADOS", con_prinex=True)
    assert [row["ID_SAREB"] for row in muestra["filas"]] == ["88001", "88002"]
    assert all(row["ID_PRINEX"] is not None for row in muestra["filas"])
    ids = [row["ID_SAREB"] for row in muestra["filas"]]
    bucket = sareb.query_bucket_vays(",".join(ids))
    assert bucket["filas"] == muestra["filas"]
    assert bucket["sin_resultado"] == []
    assert captured[0][1] == ("ALQUILADOS",)
    assert "DES_BUCKET_BALANCE] = ?" in captured[0][0]
    assert _is_ids_sql(captured[0][0])
    assert "ID_SAREB]IN" in _compact_sql(captured[1][0])


def test_resumen_bucket_vays_cuadra_sin_ids(monkeypatch):
    captured: dict = {}
    grouped = [
        {
            "bucket": "ALQUILADOS",
            "ds_vays": "DEFINITIVO",
            "n": 10,
            "con_prinex": 8,
            "reservados": 1,
            "con_contrato": 10,
        },
        {
            "bucket": "DONADO SEPES",
            "ds_vays": None,
            "n": 5,
            "con_prinex": 0,
            "reservados": 0,
            "con_contrato": 0,
        },
    ]

    def _fake_fetch(_database, sql, params=()):
        captured["sql"] = sql
        captured["params"] = params
        return list(grouped)

    _patch_bucket(monkeypatch, _fake_fetch)
    out = sareb.resumen_bucket_vays()
    compact = _compact_sql(captured["sql"])
    assert out["ok"] is True
    assert out["foto"] == "2026-09-03 10:35:22"
    assert out["total"] == 15
    assert out["con_prinex"] + out["sin_prinex"] == out["total"]
    assert sum(item["n"] for item in out["por_bucket"]) == out["total"]
    assert sum(item["n"] for item in out["por_ds_vays"]) == out["total"]
    assert out["con_prinex"] == 8
    assert out["sin_prinex"] == 7
    assert out["reservados"] == 1
    assert out["con_contrato"] == 10
    assert out["por_bucket"][0] == {"bucket": "ALQUILADOS", "n": 10}
    assert captured["params"] == ()
    assert "GROUPBY" in compact
    assert "COUNT(*)ASn" in compact
    assert "BALANCE.[ID_SAREB]," not in captured["sql"]
    assert "ASID_PRINEX" not in compact
    assert "REP_REO_ALQUILERES_DAY" not in captured["sql"]
    assert "N_Activos_contrato" not in captured["sql"]


def test_generar_anexo1_prueba_formato_y_excel_rango(monkeypatch):
    filas = [
        {"ID_SAREB": "88001", "ID_PRINEX": "AP-88", "DES_BUCKET_BALANCE": "ALQUILADOS"},
        {"ID_SAREB": "88002", "ID_PRINEX": "AP-89", "DES_BUCKET_BALANCE": "ALQUILADOS"},
        {"ID_SAREB": "88003", "ID_PRINEX": "AP-90", "DES_BUCKET_BALANCE": "ALQUILADOS"},
    ]

    def _fake_fetch(_database, sql, params=()):
        compact = "".join(sql.split())
        if "ID_SAREB]IN" in compact:
            wanted = {str(value) for value in params}
            return [row for row in filas if row["ID_SAREB"] in wanted]
        return list(filas)

    _patch_bucket(monkeypatch, _fake_fetch)
    out = sareb.generar_anexo1_prueba(n=3, plazo="2026-09-15")
    assert out["ok"] is True
    assert out["es_prueba"] is True
    assert out["ids"] == [88001, 88002, 88003]
    assert out["n"] == 3
    assert out["nombre"] == "PRUEBA_Anexo1_20260904_3activos.xlsx"
    assert out["plazo"] == "2026-09-15"
    art = out["_kiril_artifact"]
    assert art["filename"] == out["nombre"]
    assert art["custodiar"] is True
    content = base64.b64decode(art["content_base64"])

    preview = read_range(content, desde="A1", hasta="C15")
    assert preview["ok"] is True
    assert preview["celdas"][0][0] == sareb.ANEXO1_A1_PRUEBA
    assert preview["celdas"][1][0] == "Plazo:"
    assert preview["celdas"][1][1] == "2026-09-15"
    assert preview["celdas"][2] == [None, None, None]
    assert preview["celdas"][3] == [None, None, None]
    assert preview["celdas"][4] == list(sareb.ANEXO1_HEADERS)

    data = read_range(content, desde="A6")
    assert data["filas_devueltas"] == 3
    assert data["rango"] == "A6:C8"
    assert [row[0] for row in data["celdas"]] == [88001, 88002, 88003]
    assert {row[1] for row in data["celdas"]} == {sareb.ANEXO1_SERVICER}
    assert [row[2] for row in data["celdas"]] == ["A12", "A14", "B14"]

    wb = load_workbook(io.BytesIO(content))
    plazo_cell = wb.active["B2"].value
    assert isinstance(plazo_cell, (date, datetime))
    assert not isinstance(plazo_cell, str)
    assert (plazo_cell.date() if isinstance(plazo_cell, datetime) else plazo_cell) == date(2026, 9, 15)
    assert isinstance(wb.active["A6"].value, int)


def test_generar_anexo1_prueba_sin_filas(monkeypatch):
    _patch_bucket(monkeypatch, lambda *_args, **_kwargs: [])
    out = sareb.generar_anexo1_prueba(n=5, bucket="NO-EXISTE")
    assert out["ok"] is False
    assert out["es_prueba"] is True
    assert out["ids"] == []
    assert "_kiril_artifact" not in out


def test_muestra_sin_ids_no_lanza_detalle(monkeypatch):
    calls: list[str] = []

    def _fake_fetch(_database, sql, params=()):
        calls.append(sql)
        return []

    _patch_bucket(monkeypatch, _fake_fetch)
    out = sareb.muestra_bucket_vays(limite=5, con_prinex=True)
    assert out["ok"] is True
    assert out["filas"] == []
    assert out["limite_aplicado"] == 5
    assert len(calls) == 1
    assert _is_ids_sql(calls[0])
    assert "REP_REO_ALQUILERES_DAY" not in calls[0]


def test_ids_from_rows_dedup_y_orden():
    assert sareb._ids_from_rows(
        [{"ID_SAREB": "88001"}, {"ID_SAREB": "88001"}, {"ID_SAREB": " 88002 "}, {"ID_SAREB": ""}]
    ) == ["88001", "88002"]
    filas = [{"ID_SAREB": "88002", "x": 2}, {"ID_SAREB": "88001", "x": 1}]
    assert sareb._ordenar_filas_por_ids(filas, ["88001", "88003", "88002"]) == [
        {"ID_SAREB": "88001", "x": 1},
        {"ID_SAREB": "88002", "x": 2},
    ]


def test_muestra_sin_prinex_omite_join_vays(monkeypatch):
    captured: list[str] = []

    def _fake_fetch(_database, sql, params=()):
        captured.append(sql)
        return [{"ID_SAREB": "88001"}]

    _patch_bucket(monkeypatch, _fake_fetch)
    sareb.muestra_bucket_vays(limite=3)
    assert "TSCD_CODIGOS_PROPIOS" not in captured[0]
    assert "REP_REO_ALQUILERES_DAY" not in captured[0]
    assert "TSCD_CODIGOS_PROPIOS" in captured[1]
