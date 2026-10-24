"""CWP 3.2 · Redis Streams despierta al despachador del bus (se omite si no hay Redis)."""
from __future__ import annotations

import time
import uuid

import pytest

from app.services import agent_bus as BUS


def test_senal_por_redis_despierta_al_despachador(monkeypatch):
    r = BUS._redis_client()
    try:
        assert r is not None and r.ping()
    except Exception:  # noqa: BLE001
        pytest.skip("Redis no disponible")
    from app.core.tenancy import require_tenant_id

    # Stream y grupo propios del test: si hay un stack CWP en vivo compartiendo
    # este Redis, su consumidor del grupo «cwp-bus» robaría la señal.
    monkeypatch.setattr(BUS, "STREAM_KEY", f"cwp:bus:test:{uuid.uuid4().hex[:8]}")
    monkeypatch.setattr(BUS, "STREAM_GROUP", f"cwp-bus-test-{uuid.uuid4().hex[:8]}")

    seen: list[str] = []
    monkeypatch.setattr(BUS, "dispatch_pending", lambda db, *a, **k: seen.append("despacho") or 0)
    monkeypatch.setattr(BUS.settings, "RUNS_TICKER_ENABLED", True, raising=False)
    BUS.start_bus_listener()
    try:
        time.sleep(0.5)  # el grupo de consumidores se crea en «$»
        assert BUS.signal(require_tenant_id(), "00000000-0000-0000-0000-000000000000")
        end = time.monotonic() + 8
        while not seen and time.monotonic() < end:
            time.sleep(0.1)
        assert seen, "el despachador no recibió la señal de Redis"
    finally:
        BUS.stop_bus_listener()
