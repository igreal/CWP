"""Parche KIRIL_AGENT_PATCH: parseo y preview sin SQL Server."""
from __future__ import annotations

import json
from types import SimpleNamespace

from app.services.agent_bundle_patch import (
    BundlePatchError,
    build_bundle_patch_plan,
    parse_patch_text,
)


def _skill(**overrides):
    data = dict(
        slug="sk1_perimetro",
        status="prototipo",
        summary="Resumen viejo",
        description=None,
        flujo=["Leer plantilla"],
        reglas=["No inventar filas"],
        done_when={"product_ext": [".xlsx"]},
        required_tools=["excel_rango"],
        guardrails=[],
    )
    data.update(overrides)
    return SimpleNamespace(**data)


def _agent(**overrides):
    data = dict(
        slug="de-vays",
        status="prototipo",
        mission="Misión vieja",
        reglas=["Regla vieja"],
        alcance=["ocupacion"],
        response_config={"mode": "html"},
        trigger_config=None,
        checkpoint_config=None,
        skills=[_skill()],
    )
    data.update(overrides)
    return SimpleNamespace(**data)


def _patch(**overrides) -> str:
    data = {
        "KIRIL_AGENT_PATCH": 1,
        "target_slug": "de-vays",
        "ops": [
            {
                "op": "update_agent",
                "fields": {"mission": "Misión nueva", "reglas": ["Regla nueva"]},
            }
        ],
    }
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


def test_parse_accepts_fenced_json_and_comments():
    raw = """
# nota
```json
{"KIRIL_AGENT_PATCH": 1, "target_slug": "de-vays", "ops": []}
```
"""
    data = parse_patch_text(raw)
    assert data["target_slug"] == "de-vays"


def test_parse_rejects_yaml_looking_text():
    try:
        parse_patch_text("KIRIL_AGENT_PATCH: 1\ntarget_slug: de-vays\n")
    except BundlePatchError as exc:
        assert "JSON" in exc.errors[0]
    else:
        raise AssertionError("debía fallar")


def test_preview_agent_and_skill_changes():
    raw = _patch(
        ops=[
            {"op": "update_agent", "fields": {"mission": "Misión nueva"}},
            {
                "op": "update_skill",
                "slug": "sk1_perimetro",
                "fields": {
                    "done_when": {"product_ext": [".xlsx"], "context_keys": ["stock_ok"]},
                    "flujo": ["Leer plantilla", "Cruzar"],
                },
            },
        ]
    )
    plan = build_bundle_patch_plan(_agent(), raw)
    assert plan.ok, plan.errors
    by_field = {(c.target, c.field): c for c in plan.changes}
    assert by_field[("de-vays", "mission")].status == "changed"
    assert by_field[("de-vays", "mission")].after == "Misión nueva"
    assert by_field[("sk1_perimetro", "done_when")].after == {
        "product_ext": [".xlsx"],
        "context_keys": ["stock_ok"],
    }
    assert by_field[("sk1_perimetro", "flujo")].status == "changed"


def test_rejects_wrong_target_and_unknown_skill():
    plan = build_bundle_patch_plan(_agent(), _patch(target_slug="otro"))
    assert any("no coincide" in e for e in plan.errors)

    raw = _patch(
        ops=[{"op": "update_skill", "slug": "sk9_fantasma", "fields": {"summary": "x"}}]
    )
    plan = build_bundle_patch_plan(_agent(), raw)
    assert any("no está asociada" in e for e in plan.errors)


def test_rejects_product_exts_typo_and_unknown_op():
    raw = _patch(
        ops=[
            {
                "op": "update_skill",
                "slug": "sk1_perimetro",
                "fields": {"done_when": {"product_exts": [".xlsx"]}},
            }
        ]
    )
    plan = build_bundle_patch_plan(_agent(), raw)
    assert any("product_ext" in e for e in plan.errors)

    raw = _patch(ops=[{"op": "write_knowledge", "fields": {"path": "a.md"}}])
    plan = build_bundle_patch_plan(_agent(), raw)
    assert any("no permitida" in e for e in plan.errors)


def test_rejects_noop_and_archived_agent():
    raw = _patch(ops=[{"op": "update_agent", "fields": {"mission": "Misión vieja"}}])
    plan = build_bundle_patch_plan(_agent(), raw)
    assert any("no cambia" in e for e in plan.errors)

    plan = build_bundle_patch_plan(_agent(status="archivado"), _patch())
    assert any("archivado" in e for e in plan.errors)


def test_rejects_disallowed_agent_field():
    raw = _patch(ops=[{"op": "update_agent", "fields": {"skill_slugs": ["sk1_perimetro"]}}])
    plan = build_bundle_patch_plan(_agent(), raw)
    assert any("no permitidos" in e for e in plan.errors)


def test_preview_llm_deployment_change():
    raw = _patch(ops=[{"op": "update_agent", "fields": {"llm_deployment": "gpt-4.1"}}])
    plan = build_bundle_patch_plan(_agent(), raw)
    assert plan.ok, plan.errors
    change = next(c for c in plan.changes if c.field == "llm_deployment")
    assert change.before is None
    assert change.after == "gpt-4.1"
