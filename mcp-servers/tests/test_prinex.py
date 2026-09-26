"""Tests utilidades Prinex."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.prinex import prinex_match_like_values
from shared.queries.asset_resolver import resolve_asset_id


def test_full_prinex_omits_short_suffix():
    exact, likes = prinex_match_like_values("VI-007-006-001-00C")
    assert exact == "VI-007-006-001-00C"
    assert likes == ("VI-007-006-001-00C", "%VI-007-006-001-00C%")
    assert "%001-00C%" not in likes


def test_resolve_asset_id_empty_is_error():
    out = resolve_asset_id("")
    assert out["ok"] is False
    assert "vacío" in out["error"]


def test_short_prinex_keeps_suffix():
    exact, likes = prinex_match_like_values("796-404")
    assert exact == "796-404"
    assert "%796-404%" in likes
