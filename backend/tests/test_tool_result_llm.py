"""Compacto de resultados de tool hacia el LLM. El JSON persistido no se toca."""
import json

from app.services.agent_chat_engine import _MAX_TOOL_CONTENT_CHARS, _clip_tool_content
from app.services.agent_run_engine import _with_paso
from app.services.mcp_artifacts import extract_filas, locate_result_table
from app.services.tool_result_llm import (
    CYCLE_TOOL_RESULT_MAX_CHARS,
    LLM_TOOL_RESULT_MAX_CHARS,
    compact_tool_result_for_llm,
)


def _bucket_filas(n: int = 62, *, pad: str = "") -> list[dict]:
    return [
        {
            "ID_SAREB": str(6000 + i),
            "COD_INMUEBLE_COMPLETO": f"CH-{6000 + i}",
            "DES_BUCKET_BALANCE": "Activo",
            "RESERVADO": "NO",
            "COL_A": "a" + pad,
            "COL_B": "b",
            "COL_C": "c",
            "COL_D": "d",
            "COL_E": "e",
            "COL_F": "f",
            "COL_G": "g",
            "COL_H": "h",
        }
        for i in range(n)
    ]


def _wide_ps_filas(n_rows: int = 62, n_cols: int = 300) -> list[dict]:
    filas = []
    for i in range(n_rows):
        row = {
            "CODIGO_INMUEBLE_COMPLETO": f"PK-{i:04d}",
            "SOCIEDAD": "SAREB S.A." if i % 2 == 0 else "OTRA",
        }
        for j in range(n_cols):
            row[f"COL_{j:03d}"] = f"valor-{i}-{j}-padding-xx"
        filas.append(row)
    return filas


def _mcp_wrap(filas: list, *, total: int | None = None, extra: dict | None = None) -> str:
    data = {"ok": True, "filas": filas, "total": total if total is not None else len(filas)}
    if extra:
        data.update(extra)
    return json.dumps(
        {"ok": True, "server": "sareb", "tool": "query", "data": data},
        ensure_ascii=False,
    )


def test_locate_result_table_and_extract_filas():
    payload = {"ok": True, "data": {"filas": [{"A": 1}], "total": 1}}
    located = locate_result_table(payload)
    assert located is not None
    inner, key, rows = located
    assert key == "filas"
    assert rows == [{"A": 1}]
    assert extract_filas(payload) == rows
    assert inner is payload["data"]


def test_small_json_unchanged():
    content = '{"ok": true, "total": 1}'
    assert compact_tool_result_for_llm(content, limit=CYCLE_TOOL_RESULT_MAX_CHARS) is content
    assert compact_tool_result_for_llm(content) is content


def test_bucket_under_cycle_limit_stays_full():
    ids = [str(6000 + i) for i in range(62)]
    content = _mcp_wrap(
        _bucket_filas(62),
        extra={"ids_pedidos": ids, "sin_resultado": []},
    )
    assert len(content) < CYCLE_TOOL_RESULT_MAX_CHARS
    out = compact_tool_result_for_llm(content, limit=CYCLE_TOOL_RESULT_MAX_CHARS)
    assert out is content
    parsed = json.loads(out)
    assert len(parsed["data"]["filas"]) == 62


def test_wide_table_over_cycle_limit_keeps_sample_not_filas():
    ids = [f"PK-{i:04d}" for i in range(62)]
    original = _mcp_wrap(
        _wide_ps_filas(62, 300),
        extra={"ids_pedidos": ids, "codigos_pedidos": ids, "sin_resultado": []},
    )
    assert len(original) > CYCLE_TOOL_RESULT_MAX_CHARS
    with_paso = _with_paso(original, 10)
    compacted = compact_tool_result_for_llm(with_paso, limit=CYCLE_TOOL_RESULT_MAX_CHARS)
    assert len(compacted) <= CYCLE_TOOL_RESULT_MAX_CHARS
    parsed = json.loads(compacted)
    data = parsed["data"]
    assert "filas" not in data
    assert data["filas_en_paso"] == 62
    assert data["total"] == 62
    assert data["ids_pedidos"] == ids
    assert data["paso"] == 10
    assert parsed["paso"] == 10
    assert len(data["filas_muestra"]) <= 2
    assert "hojas_ref" in data["aviso"]
    assert "paso:N" in data["aviso"]
    assert "SOCIEDAD" in data.get("recuentos", {})
    stored = json.loads(with_paso)
    assert len(stored["data"]["filas"]) == 62


def test_chat_limit_compacts_bucket():
    content = _mcp_wrap(_bucket_filas(62, pad="x" * 200))
    assert len(content) > LLM_TOOL_RESULT_MAX_CHARS
    out = compact_tool_result_for_llm(content, limit=LLM_TOOL_RESULT_MAX_CHARS)
    assert len(out) <= LLM_TOOL_RESULT_MAX_CHARS
    data = json.loads(out)["data"]
    assert "filas" not in data
    assert data["filas_en_paso"] == 62
    assert data["total"] == 62


def test_celdas_compact_same_shape():
    celdas = [["A", "B"] + [f"C{j}" for j in range(40)]]
    for i in range(80):
        celdas.append([f"a{i}", f"b{i}"] + [f"v{i}-{j}-padding" for j in range(40)])
    content = json.dumps({"ok": True, "celdas": celdas, "total": 80}, ensure_ascii=False)
    assert len(content) > LLM_TOOL_RESULT_MAX_CHARS
    out = compact_tool_result_for_llm(content, limit=LLM_TOOL_RESULT_MAX_CHARS)
    parsed = json.loads(out)
    assert "celdas" not in parsed
    assert parsed["filas_en_paso"] == 81
    assert parsed["filas_muestra"]


def test_non_json_still_clips():
    huge = "x" * (LLM_TOOL_RESULT_MAX_CHARS + 5000)
    clipped = compact_tool_result_for_llm(huge, limit=LLM_TOOL_RESULT_MAX_CHARS)
    assert len(clipped) <= LLM_TOOL_RESULT_MAX_CHARS
    assert clipped.endswith("…[resultado recortado]")


def test_chat_clip_delegates_to_compact():
    assert _MAX_TOOL_CONTENT_CHARS == LLM_TOOL_RESULT_MAX_CHARS
    content = _mcp_wrap(_bucket_filas(62, pad="x" * 200))
    clipped = _clip_tool_content(content)
    data = json.loads(clipped)["data"]
    assert data["filas_en_paso"] == 62
    assert "filas" not in data
