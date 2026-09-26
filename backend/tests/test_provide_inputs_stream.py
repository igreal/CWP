"""El stream de inputs no debe cortarse cuando ya están todas las claves."""
import asyncio

from app.services.agent_run_service import _pending_input_requests


def test_pending_empty_when_all_keys_present():
    waiting = {"type": "input", "requests": [{"key": "excel_perimetro"}, {"key": "fecha"}]}
    assert _pending_input_requests(waiting, {"excel_perimetro": {}, "fecha": "01/10/2026"}) == []


def test_pending_keeps_missing_key():
    waiting = {"requests": [{"key": "excel_perimetro"}, {"key": "fecha"}]}
    left = _pending_input_requests(waiting, {"excel_perimetro": {}})
    assert [r["key"] for r in left] == ["fecha"]


def test_pending_none_waiting_means_complete():
    assert _pending_input_requests(None, {"fecha": "01/10/2026"}) == []


def test_stream_run_events_opens_and_closes_own_session(monkeypatch):
    """FastAPI cierra la sesión del request antes de iterar la respuesta SSE:
    el generador debe trabajar con una sesión propia y cerrarla al acabar."""
    from app.api import runs as runs_api

    class FakeSession:
        closed = False

        def close(self):
            self.closed = True

    fake = FakeSession()
    monkeypatch.setattr(runs_api, "SessionLocal", lambda: fake)

    seen: dict[str, object] = {}

    def factory(session):
        seen["session"] = session
        yield ("status", {"message": "trabajando"})

    response = runs_api._stream_run_events(factory)

    async def consume():
        return [chunk async for chunk in response.body_iterator]

    chunks = asyncio.run(consume())

    assert seen["session"] is fake
    assert fake.closed
    assert any("trabajando" in str(c) for c in chunks)
