"""Fusión del briefing: pasos tabulares no se evictan por lecturas recientes."""
from app.services.cycle_briefing import merge_step_briefs


def _step(seq: int, tool: str, filas=None, *cols):
    return {
        "seq": seq,
        "tool": tool,
        "ok": True,
        "filas": filas,
        "columnas": list(cols),
    }


def test_merge_pins_bucket_after_knowledge_reads():
    newest_first = [
        _step(seq, "leer_conocimiento") for seq in range(32, 12, -1)
    ] + [
        _step(12, "query_bucket_vays", 4, "ID_SAREB", "CD_PROMOCION_PRNX"),
    ]
    merged = merge_step_briefs(newest_first, recent=15, pinned=12)
    seqs = [item["seq"] for item in merged]
    assert 12 in seqs
    bucket = next(item for item in merged if item["seq"] == 12)
    assert bucket["tool"] == "query_bucket_vays"
    assert "CD_PROMOCION_PRNX" in bucket["columnas"]
    assert seqs == sorted(seqs)
    assert 32 in seqs
    assert 18 in seqs
    assert 13 not in seqs


def test_merge_recent_only_when_no_tables():
    newest_first = [_step(seq, "leer_conocimiento") for seq in range(20, 0, -1)]
    merged = merge_step_briefs(newest_first, recent=15, pinned=12)
    assert [item["seq"] for item in merged] == list(range(6, 21))
