"""done_when: normalización e inferencia de fase sin base de datos."""
from types import SimpleNamespace

from app.services.cycle_briefing import infer_phase
from app.services.skill_done_when import missing_done_when, normalize_done_when


def _skill(slug: str, name: str, done_when=None):
    return SimpleNamespace(
        slug=slug,
        name=name,
        status="publicado",
        done_when=done_when or {},
    )


def _vays_agent():
    return SimpleNamespace(skills=[
        _skill("sk1_entrada", "Entrada", {"product_ext": [".xlsx", ".xls"]}),
        _skill("vays_sk2_paradas", "Paradas", {
            "context_keys": ["reservados_ok", "fecha_confirmada"],
        }),
        _skill("vays_sk3_tubo", "Tubo"),
    ])


def test_normalize_done_when_strips_empty_and_dupes():
    assert normalize_done_when(None) == {}
    assert normalize_done_when({"product_ext": ["xlsx", ".XLSX", "nope!!"]}) == {
        "product_ext": [".xlsx"],
    }
    assert normalize_done_when({
        "product_ext": [],
        "context_keys": ["", "reservados_ok", "reservados_ok"],
    }) == {"context_keys": ["reservados_ok"]}


def test_missing_done_when_product_and_keys():
    skill = _skill("sk1", "Uno", {"product_ext": [".xlsx"], "context_keys": ["ok"]})
    assert missing_done_when(skill, product_exts=set(), present_keys=[])["product_ext"] == [".xlsx"]
    assert missing_done_when(
        skill, product_exts={".xlsx"}, present_keys=["ok"],
    ) == {}


def test_infer_phase_follows_done_when_not_excel_heuristic():
    agent = _vays_agent()
    start = infer_phase(agent, product_exts=set(), present_keys=["reservados_ok"])
    assert start["next"] == "SK1"
    assert start["done"] is None
    assert "product_ext" in start["missing"]

    mid = infer_phase(agent, product_exts={".xlsx"}, present_keys=["reservados_ok"])
    assert mid["done"] == "SK1"
    assert mid["next"] == "SK2"
    assert mid["missing"]["context_keys"] == ["fecha_confirmada"]

    last = infer_phase(
        agent,
        product_exts={".xlsx"},
        present_keys=["reservados_ok", "fecha_confirmada"],
    )
    assert last["done"] == "SK2"
    assert last["next"] == "SK3"
    assert last["missing"] == {}


def test_infer_phase_without_done_when_is_idle():
    agent = SimpleNamespace(skills=[
        _skill("sk1_entrada", "Entrada"),
        _skill("sk2_mas", "Más"),
        _skill("sk3_fin", "Fin"),
    ])
    phase = infer_phase(agent, product_exts=set(), present_keys=[])
    assert phase["next"] is None
    assert phase["done"] is None
    assert phase["missing"] == {}
