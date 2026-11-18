"""La caché de tools MCP no se comparte entre departamentos ni sirve estado editorial (CWP 9)."""
from app.core.tenancy import set_current_department, reset_current_department, tenant_scope
from app.services import mcp_tool_cache as C


def test_clave_distinta_por_departamento():
    with tenant_scope("t-1"):
        tok = set_current_department("dep-pymes")
        a = C.cache_key("mcp-investigacion", "inv_autocompletar", {"q": "iva"})
        reset_current_department(tok)
        tok = set_current_department("dep-ia")
        b = C.cache_key("mcp-investigacion", "inv_autocompletar", {"q": "iva"})
        reset_current_department(tok)
    assert a != b


def test_estado_editorial_y_fecha_no_se_cachean():
    for tool in ("backlog_resumen", "backlog_listar", "pieza_ver", "pieza_listar", "registro_listar",
                 "contenidos_estado", "cuenta_listar", "listar_destinos", "inv_fecha"):
        assert not C.should_cache_tool(tool), tool
    assert C.should_cache_tool("inv_autocompletar")
