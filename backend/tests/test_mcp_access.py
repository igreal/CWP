from types import SimpleNamespace

from app.core.mcp_access import access_allows_tool
from app.core.mcp_governance import (
    GOVERNANCE_EXTERNAL,
    GOVERNANCE_UNCLASSIFIED,
    GOVERNANCE_WRITE,
    has_external_effect,
    normalize_governance,
    requires_explicit_grant,
)
from app.services.user_tool_access import UserToolAccess


def test_normalize_governance_unknown_is_unclassified():
    assert normalize_governance("") == GOVERNANCE_UNCLASSIFIED
    assert normalize_governance("Escritura?") == GOVERNANCE_UNCLASSIFIED
    assert normalize_governance("write") == GOVERNANCE_WRITE
    assert normalize_governance("external") == GOVERNANCE_EXTERNAL
    assert has_external_effect("write") is False
    assert has_external_effect("external") is True
    assert has_external_effect("") is False
    assert requires_explicit_grant("write") is True
    assert requires_explicit_grant("external") is True
    assert requires_explicit_grant("read") is False


def test_access_all_allows_any_tool():
    assert access_allows_tool("all", "tool-1", set()) is True
    assert access_allows_tool("all", "tool-1", set(), governance="read") is True


def test_access_all_does_not_grant_write_external_or_unclassified():
    assert access_allows_tool("all", "tool-1", set(), governance="write") is False
    assert access_allows_tool("all", "tool-1", set(), governance="external") is False
    assert access_allows_tool("all", "tool-1", set(), governance="") is False
    assert access_allows_tool("all", "tool-1", set(), governance="legacy") is False
    assert access_allows_tool("custom", "tool-1", {"tool-1"}, governance="write") is True
    assert access_allows_tool("custom", "tool-1", {"tool-1"}, governance="external") is True
    assert access_allows_tool("custom", "tool-1", {"tool-1"}, governance="") is False


def test_access_none_blocks_all():
    assert access_allows_tool("none", "tool-1", {"tool-1"}) is False
    assert access_allows_tool(None, "tool-1", {"tool-1"}) is False


def test_access_full_allows_all_classified_tools():
    assert access_allows_tool("full", "tool-1", set(), governance="read") is True
    assert access_allows_tool("full", "tool-1", set(), governance="write") is True
    assert access_allows_tool("full", "tool-1", set(), governance="external") is True
    # Sin clasificar y legado siguen fail-closed también para «full».
    assert access_allows_tool("full", "tool-1", set(), governance="") is False
    assert access_allows_tool("full", "tool-1", set(), governance="legacy") is False


def test_access_custom_uses_allowlist():
    assert access_allows_tool("custom", "tool-1", {"tool-1"}) is True
    assert access_allows_tool("custom", "tool-2", {"tool-1"}) is False


def test_user_tool_access_intersection():
    server = SimpleNamespace(slug="judicial")
    tool_list = SimpleNamespace(id="t-list", name="list_expedientes_sae", governance="read")
    tool_detail = SimpleNamespace(id="t-detail", name="get_expediente_sae", governance="read")

    access = UserToolAccess(
        access_level_by_server={"judicial": "custom"},
        allowed_tool_ids={"t-list"},
    )
    assert access.is_tool_allowed(tool_list, server) is True
    assert access.is_tool_allowed(tool_detail, server) is False


def test_user_tool_access_server_without_grant_is_denied():
    server = SimpleNamespace(slug="prinex")
    tool = SimpleNamespace(id="t-1", name="get_cartera_activo", governance="read")
    access = UserToolAccess()
    assert access.is_tool_allowed(tool, server) is False


def test_user_tool_access_admin_bypass():
    server = SimpleNamespace(slug="prinex")
    tool = SimpleNamespace(id="t-1", name="get_cartera_activo", governance="read")
    access = UserToolAccess(admin_bypass=True)
    assert access.is_tool_allowed(tool, server) is True
    hidden = SimpleNamespace(id="t-2", name="sin_clase", governance="")
    assert access.is_tool_allowed(hidden, server) is False
