"""Contexto de empresa (cwp_ctx) en los MCP compartidos."""
import asyncio
import json

from shared import contaplus as C
from shared import google_client as G
from shared import tenant_ctx
from shared.tenant_ctx import tenant_tool


def test_decorator_fija_y_limpia_contexto():
    @tenant_tool
    def tool(a: str) -> str:
        return f"{a}:{tenant_ctx.tenant_slug()}:{tenant_ctx.google_token()}"

    ctx = json.dumps({"tenant": "acme", "google": {"token": "tk"}})
    assert tool("x", cwp_ctx=ctx) == "x:acme:tk"
    assert tool("x") == "x:None:None"
    assert tenant_ctx.current() is None


def test_department_id_valida_el_contexto():
    @tenant_tool
    def departamento() -> str | None:
        return tenant_ctx.department_id()

    assert departamento(cwp_ctx=json.dumps({"dept": " dept-a "})) == "dept-a"
    assert departamento(cwp_ctx=json.dumps({"dept": "  "})) is None
    assert departamento(cwp_ctx=json.dumps({"dept": 42})) is None
    assert departamento() is None


def test_slug_invalido_o_legacy_no_cambia_rutas(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_AUTH_DIR", str(tmp_path))

    @tenant_tool
    def ruta() -> str:
        return str(G.recursos_path())

    assert ruta(cwp_ctx=json.dumps({"tenant": "../x"})) == str(tmp_path / "recursos.json")
    assert ruta(cwp_ctx=json.dumps({"tenant": "acme", "legacy": True})) == str(tmp_path / "recursos.json")
    assert ruta(cwp_ctx=json.dumps({"tenant": "acme"})) == str(tmp_path / "tenants" / "acme" / "recursos.json")


def test_empresa_sin_google_no_usa_token_de_instalacion(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_AUTH_DIR", str(tmp_path))
    (tmp_path / "token.json").write_text("{}")

    @tenant_tool
    def cargar() -> str:
        try:
            G.load_credentials()
            return "ok"
        except G.GoogleNoAutorizado as exc:
            return str(exc)

    assert "Conectar Google" in cargar(cwp_ctx=json.dumps({"tenant": "acme"}))


def test_contaplus_por_empresa(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTAPLUS_DIR", str(tmp_path))

    @tenant_tool
    def base() -> str:
        return str(C.base_dir())

    assert base(cwp_ctx=json.dumps({"tenant": "acme"})).endswith("tenants/acme")
    assert not base().endswith("tenants/acme")


def test_fastmcp_expone_cwp_ctx_en_schema():
    from servers import contaplus_server as S

    tools = asyncio.run(S.mcp.list_tools())
    t = next(t for t in tools if t.name == "contaplus_mayor")
    props = t.inputSchema["properties"]
    assert "cwp_ctx" in props and "empresa" in props
    assert "cwp_ctx" not in t.inputSchema.get("required", [])
