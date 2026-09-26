"""Veredictos del sondeo ALSPM_OTHERS (sin SQL)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from probe_alspm_others import verdict_foto


def test_append_when_same_key_in_two_cargas():
    code, _ = verdict_foto(
        has_dt_carga=True,
        unique_indexes=[],
        n_cargas=3,
        keys_en_varias_cargas=12,
    )
    assert code == "APPEND"


def test_replace_when_unique_without_dt_carga():
    code, reason = verdict_foto(
        has_dt_carga=True,
        unique_indexes=[{"index_name": "PK_BALANCE", "columns": ["ID_SAREB"]}],
        n_cargas=1,
        keys_en_varias_cargas=0,
    )
    assert code == "REPLACE_POR_CLAVE"
    assert "PK_BALANCE" in reason


def test_inconclusive_single_load_no_unique():
    code, _ = verdict_foto(
        has_dt_carga=True,
        unique_indexes=[],
        n_cargas=1,
        keys_en_varias_cargas=0,
    )
    assert code == "INCONCLUSO"


def test_empty_table():
    code, _ = verdict_foto(
        has_dt_carga=True,
        unique_indexes=[],
        n_cargas=0,
        keys_en_varias_cargas=0,
    )
    assert code == "VACIA"
