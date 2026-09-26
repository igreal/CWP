"""Errores SQL se envuelven como DatabaseError (visibles desde Kiril)."""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pyodbc
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.db import DatabaseError, _query_timeout_s, connect, fetch_all


def test_fetch_all_envuelve_error_odbc():
    conn = MagicMock()
    cur = MagicMock()
    conn.cursor.return_value = cur
    cur.execute.side_effect = pyodbc.Error("08001", "fake odbc")

    with patch("shared.db.connect", return_value=conn):
        with pytest.raises(DatabaseError, match="Error SQL") as excinfo:
            fetch_all("REPORTING_SAREB", "SELECT 1")
    assert "fake odbc" in str(excinfo.value)
    conn.close.assert_called_once()


def test_fetch_all_timeout_query_mensaje_claro():
    conn = MagicMock()
    cur = MagicMock()
    conn.cursor.return_value = cur
    conn.timeout = 90
    cur.execute.side_effect = pyodbc.Error("HY008", "Query timeout expired")

    with patch("shared.db.connect", return_value=conn):
        with pytest.raises(DatabaseError, match="tiempo máximo \\(90 s\\)") as excinfo:
            fetch_all("ALSPM_OTHERS", "SELECT 1")
    assert "ALSPM_OTHERS" in str(excinfo.value)
    conn.close.assert_called_once()


def test_connect_asigna_query_timeout(monkeypatch):
    fake_conn = MagicMock()
    monkeypatch.setattr("shared.db.pyodbc.connect", lambda *_args, **_kwargs: fake_conn)
    monkeypatch.setattr(
        "shared.db.sql_config",
        lambda: type("Cfg", (), {"odbc_string": "DSN=x", "host": "h"})(),
    )
    out = connect("ALSPM_OTHERS", query_timeout=45)
    assert out is fake_conn
    assert fake_conn.timeout == 45


def test_query_timeout_env_invalido(monkeypatch):
    monkeypatch.setenv("MSSQL_QUERY_TIMEOUT", "nope")
    assert _query_timeout_s() == 90
    monkeypatch.setenv("MSSQL_QUERY_TIMEOUT", "0")
    assert _query_timeout_s() == 1
