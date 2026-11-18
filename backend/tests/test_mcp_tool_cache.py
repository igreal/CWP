"""Exclusiones de la cache Redis de tools MCP."""
from app.services.mcp_tool_cache import should_cache_tool


def test_afiliacion_no_se_cachea():
    for tool in ("af_programas", "af_productos", "af_enlaces", "af_informe", "af_oportunidades"):
        assert should_cache_tool(tool) is False


def test_ficheros_y_lista_explicita_no_se_cachean():
    assert should_cache_tool("fs_listar") is False
    assert should_cache_tool("search_activos") is False


def test_lectura_normal_si_se_cachea():
    assert should_cache_tool("sheets_consultar") is True
