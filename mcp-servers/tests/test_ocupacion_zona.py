"""Coerción de argumentos y agregación del lote de ocupación por zona (sin SQL)."""
from __future__ import annotations

from datetime import date, timedelta

from shared.queries.gdp import _aggregate_posesion_rows, _as_limite, _as_text, _codigo_plano, _count_menores


def test_as_text_acepta_cp_numerico():
    assert _as_text(46600) == "46600"
    assert _as_text(46600.0) == "46600"
    assert _as_text("46600") == "46600"
    assert _as_text(None) == ""
    assert _as_text("") == ""


def test_as_limite_acota():
    assert _as_limite("50") == 50
    assert _as_limite(0) == 1
    assert _as_limite(999) == 100
    assert _as_limite("no") == 50


def test_codigo_plano_quita_guiones():
    assert _codigo_plano("12-345-67") == _codigo_plano("1234567")


def test_aggregate_posesion_abierta_gana():
    posesiones, ids = _aggregate_posesion_rows(
        [
            {
                "ID_PRINEX": "AB-1",
                "ID_INMUEBLE": 10,
                "ID_POSESION": 1,
                "FECHA_ENTRADA": date(2020, 1, 1),
                "FECHA_CIERRE": date(2021, 1, 1),
                "NUMERO_FAMILIAS": 1,
                "DESC_ESTADO_POSESION": "cerrada",
            },
            {
                "ID_PRINEX": "AB-1",
                "ID_INMUEBLE": 10,
                "ID_POSESION": 2,
                "FECHA_ENTRADA": date(2022, 1, 1),
                "FECHA_CIERRE": None,
                "NUMERO_FAMILIAS": 2,
                "DESC_ESTADO_POSESION": "ocupado",
            },
        ]
    )
    key = _codigo_plano("AB-1")
    assert posesiones[key]["abierta"] is True
    assert posesiones[key]["familias"] == 2
    assert ids[key] == 10


def test_count_menores():
    menor = date.today() - timedelta(days=10 * 365)
    mayor = date.today() - timedelta(days=30 * 365)
    assert _count_menores([{"FECHA_NACIMIENTO": menor}, {"FECHA_NACIMIENTO": mayor}]) == 1
