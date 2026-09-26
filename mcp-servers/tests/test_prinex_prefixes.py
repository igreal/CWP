"""Tests prefijos Prinex AP/VI."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.prinex_prefixes import resolve_prinex_prefix


def test_prefijo_explicit_ap():
    code, label = resolve_prinex_prefix(prefijo="AP")
    assert code == "AP"
    assert label == "Parking"


def test_tipologia_vivienda():
    code, label = resolve_prinex_prefix(tipologia="busco una vivienda")
    assert code == "VI"
    assert label == "Vivienda"


def test_tipologia_parking_alias():
    code, label = resolve_prinex_prefix(tipologia="plaza de garaje")
    assert code == "AP"


def test_prefijo_over_tipologia():
    code, _ = resolve_prinex_prefix(prefijo="VI", tipologia="parking")
    assert code == "VI"


def test_unknown_returns_none():
    assert resolve_prinex_prefix(tipologia="local comercial") == (None, None)
