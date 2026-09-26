"""Briefing de reanudación de un ciclo: hitos, claves, pasos útiles y fase.

La fase la declaran las skills (`done_when`). Sin criterios, el motor no infiere.
"""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.agent_run import AgentRun, AgentRunStep, RunFile
from app.models.skill import Skill
from app.services.mcp_artifacts import (
    data_row_count,
    extract_filas,
    load_tool_result,
    result_column_names,
)
from app.services.platform_catalog_service import filter_runtime_skills
from app.services.skill_done_when import (
    missing_done_when,
    missing_hint,
    normalize_ext,
    skill_done_when,
)

_SKILL_SEQ_RE = re.compile(r"(?i)sk(\d+)")
_XLSX_EXT = (".xlsx", ".xls", ".xlsm")
STEP_BRIEF_RECENT = 15
STEP_BRIEF_SCAN = 80
PINNED_TABULAR_CAP = 12
COLS_BRIEF_CAP = 12
# Compat: tests o imports antiguos.
STEP_BRIEF_CAP = STEP_BRIEF_RECENT


def skill_phase_label(skill: Skill) -> str:
    match = _SKILL_SEQ_RE.search(skill.slug or "")
    if match:
        return f"SK{match.group(1)}"
    return (skill.name or skill.slug or "skill").strip()


def marked_hitos(db: Session, run: AgentRun) -> list[str]:
    steps = (
        db.query(AgentRunStep)
        .filter(AgentRunStep.run_id == run.id, AgentRunStep.kind == "hito")
        .order_by(AgentRunStep.seq.asc())
        .all()
    )
    titles: list[str] = []
    for step in steps:
        title = (step.title or "").strip()
        if title and title not in titles:
            titles.append(title)
    return titles


def context_key_names(run: AgentRun) -> list[str]:
    ctx = run.context if isinstance(run.context, dict) else {}
    return [str(k) for k in ctx.keys() if str(k).strip()]


def gate_keys(agent: Agent) -> list[str]:
    """Claves de parada humana: la unión de tool_preconditions, sin finish_requires."""
    from app.services.agent_run_engine import tool_preconditions

    seen: list[str] = []
    for keys in tool_preconditions(agent).values():
        for key in keys:
            if key not in seen:
                seen.append(key)
    return seen


def _xlsx_context_keys(run: AgentRun, *, kind: str) -> list[str]:
    """Claves de contexto cuyo valor es un Excel de ese kind (producto ≠ aportación)."""
    ctx = run.context if isinstance(run.context, dict) else {}
    keys: list[str] = []
    for key, val in ctx.items():
        if not isinstance(val, dict):
            continue
        if str(val.get("kind") or "").strip() != kind:
            continue
        nombre = str(val.get("nombre") or val.get("filename") or "").lower()
        if nombre.endswith(_XLSX_EXT) and str(key) not in keys:
            keys.append(str(key))
    return keys


def aportacion_excel_keys(run: AgentRun) -> list[str]:
    """Insumos subidos por una persona. No cuentan como producto de fase."""
    return _xlsx_context_keys(run, kind="aportacion")


def product_excel_keys(db: Session, run: AgentRun) -> list[str]:
    """Etiquetas de productos tabulares del ciclo (briefing). No gobiernan la fase."""
    keys: list[str] = []
    files = (
        db.query(RunFile)
        .filter(RunFile.run_id == run.id)
        .order_by(RunFile.created_at.asc())
        .all()
    )
    for rf in files:
        name = (rf.filename or "").lower()
        if rf.kind == "producto" and name.endswith(_XLSX_EXT):
            label = (rf.context_key or rf.filename or "").strip()
            if label and label not in keys:
                keys.append(label)
    for key in _xlsx_context_keys(run, kind="producto"):
        if key not in keys:
            keys.append(key)
    return keys


def product_artifact_exts(db: Session, run: AgentRun) -> set[str]:
    """Extensiones de ficheros kind=producto (RunFile + contexto)."""
    exts: set[str] = set()
    files = db.query(RunFile).filter(RunFile.run_id == run.id).all()
    for rf in files:
        if rf.kind != "producto":
            continue
        ext = normalize_ext("." + (rf.filename or "").rsplit(".", 1)[-1] if "." in (rf.filename or "") else "")
        if ext:
            exts.add(ext)
    ctx = run.context if isinstance(run.context, dict) else {}
    for val in ctx.values():
        if not isinstance(val, dict):
            continue
        if str(val.get("kind") or "").strip() != "producto":
            continue
        nombre = str(val.get("nombre") or val.get("filename") or "")
        if "." not in nombre:
            continue
        ext = normalize_ext("." + nombre.rsplit(".", 1)[-1])
        if ext:
            exts.add(ext)
    return exts


def infer_phase(
    agent: Agent,
    *,
    product_exts: set[str] | list[str],
    present_keys: list[str] | set[str],
) -> dict[str, Any]:
    """Primera skill con done_when incumplido. Sin ningún done_when, no hay fase."""
    skills = filter_runtime_skills(getattr(agent, "skills", None))
    if not any(skill_done_when(s) for s in skills):
        return {"done": None, "next": None, "hint": None, "missing": {}}

    have_exts = set(product_exts)
    present = list(present_keys)
    last_satisfied = -1
    done_label: str | None = None
    for index, skill in enumerate(skills):
        criteria = skill_done_when(skill)
        if not criteria:
            continue
        missing = missing_done_when(skill, product_exts=have_exts, present_keys=present)
        if missing:
            return {
                "done": done_label,
                "next": skill_phase_label(skill),
                "hint": missing_hint(missing),
                "missing": missing,
            }
        last_satisfied = index
        done_label = skill_phase_label(skill)

    nxt = skills[last_satisfied + 1] if last_satisfied + 1 < len(skills) else None
    return {
        "done": done_label,
        "next": skill_phase_label(nxt) if nxt is not None else None,
        "hint": "criterios de fase cubiertos" if nxt is not None else "fases declaradas cubiertas",
        "missing": {},
    }


def _step_tool_name(step: AgentRunStep) -> str:
    detail = step.detail if isinstance(step.detail, dict) else {}
    tool = str(detail.get("tool") or "").strip()
    if tool:
        return tool
    title = (step.title or "").strip()
    if title.startswith("tool fallida:"):
        return title.split(":", 1)[-1].strip() or title
    for prefix in ("[EN SECO] ", "efecto externo · ", "escritura interna · ", "conocimiento · "):
        if title.startswith(prefix):
            title = title[len(prefix):].strip()
    return title or "tool"


def _brief_from_step(run: AgentRun, step: AgentRunStep) -> dict[str, Any]:
    detail = step.detail if isinstance(step.detail, dict) else {}
    ok = detail.get("ok")
    if ok is None:
        ok = True
    stored = load_tool_result(run, step.seq)
    filas = extract_filas(stored) if stored else None
    cols = result_column_names(filas) if filas else []
    n_filas = data_row_count(filas) if filas else None
    return {
        "seq": step.seq,
        "tool": _step_tool_name(step),
        "ok": bool(ok),
        "filas": n_filas,
        "columnas": cols,
    }


def merge_step_briefs(
    newest_first: list[dict[str, Any]],
    *,
    recent: int = STEP_BRIEF_RECENT,
    pinned: int = PINNED_TABULAR_CAP,
) -> list[dict[str, Any]]:
    """Une los N más recientes con los tabulares (filas > 0), ordenados por seq."""
    kept = {item["seq"]: item for item in newest_first[:recent]}
    for item in [row for row in newest_first if row.get("filas")][:pinned]:
        kept[item["seq"]] = item
    return [kept[seq] for seq in sorted(kept)]


def useful_step_briefs(db: Session, run: AgentRun) -> list[dict[str, Any]]:
    """Últimos pasos + los tabulares antiguos (bucket, perímetro, PS).

    Un cap solo reciente evictaba query_bucket_vays tras lecturas de knowledge.
    """
    scanned = (
        db.query(AgentRunStep)
        .filter(AgentRunStep.run_id == run.id, AgentRunStep.kind == "tool_call")
        .order_by(AgentRunStep.seq.desc())
        .limit(STEP_BRIEF_SCAN)
        .all()
    )
    newest_first = [_brief_from_step(run, step) for step in scanned]
    return merge_step_briefs(newest_first)


def _format_step_line(brief: dict[str, Any]) -> str:
    bits = [
        f"paso:{brief['seq']}",
        str(brief["tool"]),
        "ok" if brief["ok"] else "error",
    ]
    if brief.get("filas") is not None:
        bits.append(f"{brief['filas']} filas")
    cols = brief.get("columnas") or []
    if cols:
        shown = cols[:COLS_BRIEF_CAP]
        extra = len(cols) - len(shown)
        tail = f" (+{extra})" if extra else ""
        bits.append("cols: " + ", ".join(shown) + tail)
    return "- " + " · ".join(bits)


def _phase_sentence(phase: dict[str, str | None]) -> str:
    done = phase.get("done")
    nxt = phase.get("next")
    hint = phase.get("hint") or ""
    if done and nxt:
        return f"{done} hecha. Ejecuta {nxt} ({hint})."
    if nxt:
        return f"Ejecuta {nxt} ({hint})."
    if hint:
        return hint[0].upper() + hint[1:] + "."
    return "Continúa desde el estado del ciclo."


def build_resume_briefing(db: Session, agent: Agent, run: AgentRun) -> str:
    from app.services.agent_run_engine import finish_requires

    hitos = marked_hitos(db, run)
    present = context_key_names(run)
    gates = gate_keys(agent)
    missing_gates = [k for k in gates if k not in present]
    finish = [k for k in finish_requires(agent) if k not in present]
    products = product_excel_keys(db, run)
    aportes = aportacion_excel_keys(run)
    phase = infer_phase(
        agent,
        product_exts=product_artifact_exts(db, run),
        present_keys=present,
    )
    steps = useful_step_briefs(db, run)

    lines = [
        "BRIEFING DE REANUDACIÓN (no relistas knowledge; no reconsultes un paso ok):",
        f"- Hitos ya marcados: {', '.join(hitos) if hitos else '(ninguno)'}.",
        f"- Claves de contexto: {', '.join(present) if present else '(ninguna)'}.",
        f"- Claves de parada pendientes: {', '.join(missing_gates) if missing_gates else '(ninguna)'}.",
    ]
    if finish:
        lines.append(f"- Claves de cierre pendientes: {', '.join(finish)}.")
    if aportes:
        lines.append(f"- Aportaciones (insumo de persona): {', '.join(aportes)}.")
    if products:
        lines.append(f"- Productos del ciclo: {', '.join(products)}.")
    else:
        lines.append("- Productos del ciclo: (ninguno).")
    lines.append(f"- Fase: {_phase_sentence(phase)}")
    if steps:
        lines.append("- Pasos reutilizables (tool, ok, filas, columnas; sin payloads):")
        lines.extend(_format_step_line(item) for item in steps)
    else:
        lines.append("- Pasos reutilizables: (el ciclo acaba de empezar, sin pasos previos).")
    return "\n".join(lines)


def resume_event_directive(db: Session, agent: Agent, run: AgentRun) -> str:
    present = context_key_names(run)
    phase = infer_phase(
        agent,
        product_exts=product_artifact_exts(db, run),
        present_keys=present,
    )
    reusable = [
        f"paso:{item['seq']}"
        for item in useful_step_briefs(db, run)
        if item["ok"]
    ]
    done = phase.get("done")
    nxt = phase.get("next")
    parts: list[str] = []
    if done and nxt:
        parts.append(f"{done} hecha. Ejecuta {nxt}.")
    elif nxt:
        parts.append(f"Ejecuta {nxt}.")
    else:
        parts.append("Sigue desde el estado del briefing.")
    parts.append("No relistes knowledge. No reconsultes un paso ok.")
    if reusable:
        listed = ", ".join(reusable[:8])
        verb = "sigue válido" if len(reusable) == 1 else "siguen válidos"
        parts.append(f"{listed} {verb}.")
    return " ".join(parts)
