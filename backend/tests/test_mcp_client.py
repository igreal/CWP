from inspect import signature

from app.services.mcp_client import _sse_client_kwargs


def test_sse_client_kwargs_alineados_con_sql_timeout(monkeypatch):
    from app.core import config
    from app.services import mcp_client

    monkeypatch.setattr(mcp_client.settings, "MCP_SSE_CONNECT_TIMEOUT_S", 15)
    monkeypatch.setattr(mcp_client.settings, "MCP_SSE_READ_TIMEOUT_S", 120)
    kwargs = _sse_client_kwargs()
    from mcp.client.sse import sse_client

    params = signature(sse_client).parameters
    if "timeout" in params:
        assert kwargs["timeout"] == 15
    if "sse_read_timeout" in params:
        assert kwargs["sse_read_timeout"] == 120
    assert config.settings.MCP_SSE_READ_TIMEOUT_S > 90
