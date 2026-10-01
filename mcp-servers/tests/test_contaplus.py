"""Conector ContaPlus: DBF, saldos, morosidad y fichero de enlace SUENLACE.DAT."""
from __future__ import annotations

import datetime as dt
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared import contaplus as C  # noqa: E402
from shared import demo_fincas as D  # noqa: E402
from shared.dbf import iter_records, write_dbf  # noqa: E402


@pytest.fixture()
def cp(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTAPLUS_DIR", str(tmp_path))
    monkeypatch.delenv("CONTAPLUS_EMPRESAS_JSON", raising=False)
    import importlib

    sys.path.insert(0, str(ROOT / "servers"))
    demo = importlib.import_module("contaplus_demo")
    demo.generar(forzar=True)
    return tmp_path


def test_dbf_roundtrip(tmp_path):
    p = tmp_path / "X.DBF"
    write_dbf(p, [("COD", "C", 12, 0), ("IMP", "N", 16, 2), ("F", "D", 8, 0), ("OK", "L", 1, 0)],
              [{"COD": "43000001", "IMP": Decimal("12.5"), "F": dt.date(2026, 1, 2), "OK": True},
               {"COD": "Año ñ", "IMP": -3, "F": None, "OK": False}])
    recs = list(iter_records(p))
    assert recs[0] == {"COD": "43000001", "IMP": Decimal("12.50"), "F": dt.date(2026, 1, 2), "OK": True}
    assert recs[1]["COD"] == "Año ñ" and recs[1]["IMP"] == Decimal("-3.00") and recs[1]["F"] is None


def test_empresas_y_cuadre(cp):
    emps = {e.codigo: e for e in C.listar_empresas()}
    assert set(emps) == {"001", "002", "003"}
    assert C.empresa("CP-002").codigo == "002"
    for e in emps.values():
        assert sum(s["saldo"] for s in C.saldos(e)) == 0  # partida doble


def test_deudores_coinciden_con_demo(cp):
    c = D.COMUNIDADES[0]
    res = {r["titular"].split(" ")[0]: r for r in C.deudores(C.empresa(c["id"]), hoy=dt.date(2026, 9, 30))}
    for prop, meses in c["morosos"].items():
        assert res[prop]["recibos_pendientes"] == meses
        p = next(x for x in D.propietarios(c) if x["propiedad"] == prop)
        assert res[prop]["deuda"] == D.cuota_mensual(c, p) * meses


def test_mayor_saldo_acumulado(cp):
    e = C.empresa("001")
    m = C.mayor(e, "57200001", desde=dt.date(2026, 2, 1), hasta=dt.date(2026, 2, 28))
    assert m["saldo_inicial"] != 0
    assert m["movimientos"][-1]["saldo"] == m["saldo_final"]
    with pytest.raises(C.ContaPlusError):
        C.mayor(e, "99999999")


def test_validacion_rechaza_descuadre_y_subcuenta(cp):
    e = C.empresa("001")
    _, errores, _ = C.normalizar_asientos(e, [{"fecha": "2026-09-30", "concepto": "x", "apuntes": [
        {"subcuenta": "62200000", "debe": 10}, {"subcuenta": "12345678", "haber": 9}]}])
    assert any("descuadrado" in x for x in errores)
    assert any("12345678" in x for x in errores)
    _, errores, _ = C.normalizar_asientos(e, [{"fecha": "30/09/2026", "concepto": "x", "apuntes": [
        {"subcuenta": "62200000", "debe": 10, "haber": 10}, {"subcuenta": "40000003", "haber": 0}]}])
    assert any("uno y solo uno" in x for x in errores)


def test_suenlace_posiciones(cp):
    e = C.empresa("001")
    r = C.preparar_lote(e, json.dumps([{"fecha": "2026-09-30", "documento": "F-9921", "concepto": "Reparación bajante",
                                        "apuntes": [{"subcuenta": "62200000", "debe": 250.75},
                                                    {"subcuenta": "40000003", "haber": 250.75}]}]), "prueba")
    assert r["ok"], r
    lines = (C.enlace_dir() / r["carpeta"] / "SUENLACE.DAT").read_bytes().decode("ascii").split("\r\n")
    l1 = lines[0]
    assert len(l1) == C.SUENLACE_LONGITUD
    field = lambda line, a, n: line[a - 1: a - 1 + n]  # noqa: E731
    assert int(field(l1, 1, 6)) == r["primer_asiento"]
    assert field(l1, 7, 8) == "20260930"
    assert field(l1, 15, 12).strip() == "62200000"
    assert field(l1, 27, 12).strip() == "40000003"
    assert field(l1, 55, 25).strip() == "Reparacion bajante"   # sin tildes
    assert field(l1, 130, 10).strip() == "F-9921"
    assert field(l1, 238, 1) == "2"
    assert Decimal(field(l1, 239, 16)) == Decimal("250.75")
    assert Decimal(field(lines[1], 255, 16)) == Decimal("250.75")
    # el siguiente lote continúa la numeración aunque el anterior no se haya importado
    r2 = C.preparar_lote(e, [{"fecha": "2026-09-30", "concepto": "Otro", "apuntes": [
        {"subcuenta": "62600000", "debe": 1}, {"subcuenta": "57200001", "haber": 1}]}], "dos")
    assert r2["primer_asiento"] == r["ultimo_asiento"] + 1
    assert len(C.listar_lotes(e)) == 2


def test_lote_con_errores_no_escribe(cp):
    e = C.empresa("001")
    r = C.preparar_lote(e, [{"fecha": "2026-09-30", "concepto": "x", "apuntes": [{"subcuenta": "62200000", "debe": 1}]}])
    assert not r["ok"] and not (C.enlace_dir() / "001" / "pendientes").exists()
