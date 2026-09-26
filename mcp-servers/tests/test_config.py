"""Resolución del driver ODBC (sin SQL)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.config import resolve_odbc_driver


def test_keeps_preferred_when_installed():
    assert (
        resolve_odbc_driver(
            "ODBC Driver 18 for SQL Server",
            ["SQL Server", "ODBC Driver 18 for SQL Server"],
        )
        == "ODBC Driver 18 for SQL Server"
    )


def test_falls_back_to_17_on_mdp_image():
    assert (
        resolve_odbc_driver(
            "ODBC Driver 18 for SQL Server",
            ["SQL Server", "ODBC Driver 17 for SQL Server"],
        )
        == "ODBC Driver 17 for SQL Server"
    )


def test_keeps_preferred_when_list_empty():
    assert (
        resolve_odbc_driver("ODBC Driver 18 for SQL Server", [])
        == "ODBC Driver 18 for SQL Server"
    )
