"""Tope de tools por ronda y recorte de payloads hacia el modelo."""
from types import SimpleNamespace

from app.services.agent_chat_engine import (
    _MAX_TOOL_CONTENT_CHARS,
    _assistant_message_dump,
    _cap_tool_calls,
    _clip_tool_content,
    _tool_result_message,
)
from app.services.knowledge_access import KnowledgeAccess
from app.services.llm.agent_system_prompt import build_agent_system_prompt


def _tc(name: str, call_id: str | None = None):
    return SimpleNamespace(
        id=call_id or f"call_{name}",
        function=SimpleNamespace(name=name, arguments="{}"),
    )


def test_cap_keeps_all_when_under_limit():
    calls = [_tc("a"), _tc("b")]
    kept, dropped = _cap_tool_calls(calls, 8)
    assert [c.function.name for c in kept] == ["a", "b"]
    assert dropped == 0


def test_cap_drops_excess_and_preserves_order():
    calls = [_tc(f"t{i}") for i in range(100)]
    kept, dropped = _cap_tool_calls(calls, 8)
    assert len(kept) == 8
    assert dropped == 92
    assert [c.function.name for c in kept] == [f"t{i}" for i in range(8)]


def test_cap_rejects_invalid_limit():
    calls = [_tc("a"), _tc("b"), _tc("c")]
    kept, dropped = _cap_tool_calls(calls, 0)
    assert len(kept) == 3
    assert dropped == 0
    kept, dropped = _cap_tool_calls(calls, -4)
    assert len(kept) == 3
    assert dropped == 0


def test_assistant_dump_uses_capped_calls_only():
    msg = SimpleNamespace(content=None, tool_calls=[_tc(f"t{i}") for i in range(20)])
    kept, dropped = _cap_tool_calls(msg.tool_calls, 8)
    assert dropped == 12
    dump = _assistant_message_dump(msg, tool_calls=kept)
    names = [item["function"]["name"] for item in dump["tool_calls"]]
    assert names == [f"t{i}" for i in range(8)]
    assert len(dump["tool_calls"]) == 8


def test_clip_tool_content_leaves_small_payloads():
    assert _clip_tool_content('{"ok": true}') == '{"ok": true}'


def test_clip_tool_content_truncates_huge_payloads():
    huge = "x" * (_MAX_TOOL_CONTENT_CHARS + 5000)
    clipped = _clip_tool_content(huge)
    assert len(clipped) <= _MAX_TOOL_CONTENT_CHARS
    assert clipped.endswith("…[resultado recortado]")


def test_tool_result_message_clips_content():
    huge = "y" * (_MAX_TOOL_CONTENT_CHARS + 100)
    msg = _tool_result_message("call_1", huge)
    assert msg["role"] == "tool"
    assert msg["tool_call_id"] == "call_1"
    assert len(msg["content"]) <= _MAX_TOOL_CONTENT_CHARS


def test_system_prompt_mentions_parallel_cap():
    agent = SimpleNamespace(
        name="Mario",
        mission="Consultar activos",
        reglas=[],
        skills=[],
    )
    prompt = build_agent_system_prompt(
        agent, None, knowledge_access=KnowledgeAccess(), max_tools_per_round=8
    )
    assert "máximo a 8 tools en paralelo" in prompt
    assert "No dispares el catálogo entero" in prompt
