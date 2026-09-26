"""Parche quirúrgico de agente + skills (solo superadmin).

No reimporta el dump TXT. Acepta un JSON KIRIL_AGENT_PATCH y lo contrasta
contra el estado vivo. Knowledge, MCP y alta/baja de skills quedan fuera.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.skill import Skill
from app.services import agent_catalog_service as agent_catalog
from app.services import platform_catalog_service as catalog
from app.services.agent_catalog_service import is_archived
from app.services.agent_config_audit import audit_agent_config
from app.services.skill_done_when import normalize_done_when

PATCH_KIND = "KIRIL_AGENT_PATCH"
PATCH_VERSION = 1
OP_UPDATE_AGENT = "update_agent"
OP_UPDATE_SKILL = "update_skill"
ALLOWED_OPS = frozenset({OP_UPDATE_AGENT, OP_UPDATE_SKILL})
ALLOWED_AGENT_FIELDS = frozenset(
    {
        "mission",
        "reglas",
        "alcance",
        "response_config",
        "trigger_config",
        "checkpoint_config",
        "llm_deployment",
    }
)
ALLOWED_SKILL_FIELDS = frozenset(
    {
        "summary",
        "description",
        "flujo",
        "reglas",
        "done_when",
        "required_tools",
        "guardrails",
    }
)
DONE_WHEN_KEYS = frozenset({"product_ext", "context_keys"})
_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


class BundlePatchError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


@dataclass
class BundlePatchChange:
    op: str
    target: str
    field: str
    before: Any
    after: Any
    status: str  # changed | unchanged

    def as_dict(self) -> dict[str, Any]:
        return {
            "op": self.op,
            "target": self.target,
            "field": self.field,
            "before": self.before,
            "after": self.after,
            "status": self.status,
        }


@dataclass
class BundlePatchPlan:
    target_slug: str
    agent_fields: dict[str, Any] = field(default_factory=dict)
    skill_fields: dict[str, dict[str, Any]] = field(default_factory=dict)
    changes: list[BundlePatchChange] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def parse_patch_text(raw: str) -> dict[str, Any]:
    text = (raw or "").strip().lstrip("\ufeff")
    if not text:
        raise BundlePatchError(["El parche está vacío"])
    text = _strip_leading_comments(text)
    fenced = _FENCE_RE.search(text)
    if fenced:
        text = fenced.group(1).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BundlePatchError(
            [
                "El parche debe ser JSON (KIRIL_AGENT_PATCH). "
                f"No se pudo leer: {exc.msg} (línea {exc.lineno})."
            ]
        ) from exc
    if not isinstance(data, dict):
        raise BundlePatchError(["El parche debe ser un objeto JSON"])
    return data


def build_bundle_patch_plan(agent: Agent, raw: str) -> BundlePatchPlan:
    try:
        data = parse_patch_text(raw)
    except BundlePatchError as exc:
        return BundlePatchPlan(target_slug=agent.slug, errors=list(exc.errors))

    errors: list[str] = []
    version = data.get(PATCH_KIND)
    if version not in (PATCH_VERSION, str(PATCH_VERSION)):
        errors.append(f"Falta {PATCH_KIND}: {PATCH_VERSION} (o la versión no es {PATCH_VERSION})")

    target = str(data.get("target_slug") or "").strip()
    if not target:
        errors.append("Falta target_slug")
    elif target != agent.slug:
        errors.append(f"target_slug «{target}» no coincide con el agente «{agent.slug}»")

    if is_archived(agent):
        errors.append("No se puede parchear un agente archivado. Restáuralo primero.")

    ops = data.get("ops")
    if not isinstance(ops, list) or not ops:
        errors.append("ops debe ser una lista con al menos una operación")
        return BundlePatchPlan(target_slug=agent.slug, errors=errors)

    skill_by_slug = {s.slug: s for s in (agent.skills or [])}
    agent_fields: dict[str, Any] = {}
    skill_fields: dict[str, dict[str, Any]] = {}

    for index, raw_op in enumerate(ops, start=1):
        prefix = f"ops[{index}]"
        if not isinstance(raw_op, dict):
            errors.append(f"{prefix}: cada operación debe ser un objeto")
            continue
        op = str(raw_op.get("op") or "").strip()
        if op not in ALLOWED_OPS:
            errors.append(
                f"{prefix}: op «{op or '—'}» no permitida. "
                f"v1 solo admite {', '.join(sorted(ALLOWED_OPS))}"
            )
            continue
        fields = raw_op.get("fields")
        if not isinstance(fields, dict) or not fields:
            errors.append(f"{prefix}: fields debe ser un objeto con al menos un campo")
            continue

        if op == OP_UPDATE_AGENT:
            unknown = sorted(set(fields) - ALLOWED_AGENT_FIELDS)
            if unknown:
                errors.append(f"{prefix}: campos de agente no permitidos: {', '.join(unknown)}")
                continue
            field_errors, normalized = _normalize_agent_fields(fields, prefix)
            errors.extend(field_errors)
            agent_fields.update(normalized)
            continue

        slug = str(raw_op.get("slug") or "").strip()
        if not slug:
            errors.append(f"{prefix}: update_skill requiere slug")
            continue
        skill = skill_by_slug.get(slug)
        if skill is None:
            errors.append(f"{prefix}: la skill «{slug}» no está asociada a este agente")
            continue
        if skill.status == catalog.STATUS_ARCHIVED:
            errors.append(f"{prefix}: la skill «{slug}» está archivada")
            continue
        unknown = sorted(set(fields) - ALLOWED_SKILL_FIELDS)
        if unknown:
            errors.append(f"{prefix}: campos de skill no permitidos: {', '.join(unknown)}")
            continue
        field_errors, normalized = _normalize_skill_fields(fields, prefix)
        errors.extend(field_errors)
        skill_fields.setdefault(slug, {}).update(normalized)

    if errors:
        return BundlePatchPlan(target_slug=agent.slug, errors=errors)

    changes = _diff_agent_fields(agent, agent_fields)
    for slug, fields in skill_fields.items():
        changes.extend(_diff_skill_fields(skill_by_slug[slug], slug, fields))

    if not any(c.status == "changed" for c in changes):
        errors.append("El parche no cambia ningún campo respecto al estado actual")

    return BundlePatchPlan(
        target_slug=agent.slug,
        agent_fields=agent_fields,
        skill_fields=skill_fields,
        changes=changes,
        errors=errors,
    )


def apply_bundle_patch(db: Session, agent: Agent, raw: str, user) -> BundlePatchPlan:
    plan = build_bundle_patch_plan(agent, raw)
    if not plan.ok:
        raise BundlePatchError(plan.errors)

    if plan.agent_fields:
        try:
            agent = agent_catalog.update_agent(db, agent, plan.agent_fields)
        except ValueError as exc:
            raise BundlePatchError([str(exc)]) from exc

    from fastapi import HTTPException

    for slug, fields in plan.skill_fields.items():
        try:
            catalog.update_skill(db, slug, fields, user)
        except HTTPException as exc:
            raise BundlePatchError([f"skill «{slug}»: {exc.detail}"]) from exc

    changed = [c.field for c in plan.changes if c.status == "changed"]
    audit_agent_config(
        db,
        action="Parche de configuración",
        agent_id=agent.id,
        actor_label=getattr(user, "email", None) or "superadmin",
        slug=agent.slug,
        detail=f"campos: {', '.join(changed)}" if changed else "sin cambios",
    )
    return plan


def plan_to_out(plan: BundlePatchPlan, *, dry_run: bool, applied: bool) -> dict[str, Any]:
    return {
        "dry_run": dry_run,
        "applied": applied,
        "target_slug": plan.target_slug,
        "changes": [c.as_dict() for c in plan.changes],
        "errors": plan.errors,
    }


def _strip_leading_comments(text: str) -> str:
    lines = text.splitlines()
    kept: list[str] = []
    skipping = True
    for line in lines:
        if skipping and (not line.strip() or line.lstrip().startswith("#")):
            continue
        skipping = False
        kept.append(line)
    return "\n".join(kept).strip()


def _normalize_agent_fields(fields: dict[str, Any], prefix: str) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    out: dict[str, Any] = {}
    if "mission" in fields:
        value = fields["mission"]
        if value is not None and not isinstance(value, str):
            errors.append(f"{prefix}.mission debe ser texto")
        else:
            out["mission"] = (value or "").strip() or None
    if "reglas" in fields:
        ok, cleaned = _string_list(fields["reglas"], f"{prefix}.reglas")
        if ok is None:
            errors.append(cleaned)
        else:
            out["reglas"] = ok
    if "alcance" in fields:
        ok, cleaned = _string_list(fields["alcance"], f"{prefix}.alcance")
        if ok is None:
            errors.append(cleaned)
        else:
            out["alcance"] = ok
    for name in ("response_config", "trigger_config", "checkpoint_config"):
        if name not in fields:
            continue
        value = fields[name]
        if value is not None and not isinstance(value, dict):
            errors.append(f"{prefix}.{name} debe ser un objeto")
        else:
            out[name] = value or {}
    if "llm_deployment" in fields:
        from app.services.llm.agent_limits import normalize_llm_deployment

        value = fields["llm_deployment"]
        if value is not None and not isinstance(value, str):
            errors.append(f"{prefix}.llm_deployment debe ser texto o nulo")
        else:
            try:
                out["llm_deployment"] = normalize_llm_deployment(value)
            except ValueError as exc:
                errors.append(f"{prefix}.llm_deployment: {exc}")
    return errors, out


def _normalize_skill_fields(fields: dict[str, Any], prefix: str) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    out: dict[str, Any] = {}
    for name in ("summary", "description"):
        if name not in fields:
            continue
        value = fields[name]
        if value is not None and not isinstance(value, str):
            errors.append(f"{prefix}.{name} debe ser texto")
        else:
            out[name] = (value or "").strip() or None
    for name in ("flujo", "reglas", "required_tools", "guardrails"):
        if name not in fields:
            continue
        value = fields[name]
        if not isinstance(value, list):
            errors.append(f"{prefix}.{name} debe ser una lista (se sustituye entera)")
        else:
            out[name] = value
    if "done_when" in fields:
        done_errors, normalized = _normalize_done_when_field(fields["done_when"], f"{prefix}.done_when")
        errors.extend(done_errors)
        if not done_errors:
            out["done_when"] = normalized
    return errors, out


def _normalize_done_when_field(value: Any, label: str) -> tuple[list[str], dict[str, list[str]]]:
    if not isinstance(value, dict):
        return [f"{label} debe ser un objeto con product_ext y/o context_keys"], {}
    unknown = sorted(set(value) - DONE_WHEN_KEYS)
    if unknown:
        return [
            f"{label}: claves no válidas: {', '.join(unknown)}. "
            "Usa product_ext (no product_exts) y context_keys"
        ], {}
    normalized = normalize_done_when(value)
    if "product_ext" in value and value.get("product_ext") and "product_ext" not in normalized:
        return [f"{label}.product_ext no contiene ninguna extensión válida (.xlsx, .pdf, …)"], {}
    if "context_keys" in value and value.get("context_keys") and "context_keys" not in normalized:
        return [f"{label}.context_keys no contiene ninguna clave usable"], {}
    return [], normalized


def _string_list(value: Any, label: str) -> tuple[list[str] | None, str]:
    if not isinstance(value, list):
        return None, f"{label} debe ser una lista de textos"
    if not all(isinstance(item, str) for item in value):
        return None, f"{label} solo admite textos"
    return [item.strip() for item in value if item.strip()], ""


def _diff_agent_fields(agent: Agent, fields: dict[str, Any]) -> list[BundlePatchChange]:
    changes: list[BundlePatchChange] = []
    current = {
        "mission": agent.mission,
        "reglas": list(agent.reglas or []),
        "alcance": list(agent.alcance or []),
        "response_config": dict(agent.response_config or {}),
        "trigger_config": dict(agent.trigger_config or {}) if isinstance(agent.trigger_config, dict) else {},
        "checkpoint_config": (
            dict(agent.checkpoint_config) if isinstance(agent.checkpoint_config, dict) else {}
        ),
        "llm_deployment": getattr(agent, "llm_deployment", None),
    }
    proposed = dict(current)
    if "mission" in fields:
        proposed["mission"] = fields["mission"]
    if "reglas" in fields:
        proposed["reglas"] = fields["reglas"]
    if "alcance" in fields:
        proposed["alcance"] = fields["alcance"]
    if "response_config" in fields:
        proposed["response_config"] = {**current["response_config"], **fields["response_config"]}
    if "trigger_config" in fields:
        proposed["trigger_config"] = {**current["trigger_config"], **fields["trigger_config"]}
    if "checkpoint_config" in fields:
        proposed["checkpoint_config"] = fields["checkpoint_config"]
    if "llm_deployment" in fields:
        proposed["llm_deployment"] = fields["llm_deployment"]
    for name in fields:
        changes.append(
            _change(OP_UPDATE_AGENT, agent.slug, name, current[name], proposed[name])
        )
    return changes


def _diff_skill_fields(skill: Skill, slug: str, fields: dict[str, Any]) -> list[BundlePatchChange]:
    current = {
        "summary": skill.summary,
        "description": skill.description,
        "flujo": list(skill.flujo or []),
        "reglas": list(skill.reglas or []),
        "done_when": normalize_done_when(skill.done_when),
        "required_tools": list(skill.required_tools or []),
        "guardrails": list(skill.guardrails or []),
    }
    changes: list[BundlePatchChange] = []
    for name, after in fields.items():
        before = current[name]
        if name in ("summary", "description"):
            before = (before or None) if before else None
            after = after or None
        changes.append(_change(OP_UPDATE_SKILL, slug, name, before, after))
    return changes


def _change(op: str, target: str, field_name: str, before: Any, after: Any) -> BundlePatchChange:
    same = _canonical(before) == _canonical(after)
    return BundlePatchChange(
        op=op,
        target=target,
        field=field_name,
        before=before,
        after=after,
        status="unchanged" if same else "changed",
    )


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
