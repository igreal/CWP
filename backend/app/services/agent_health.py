"""Kiril 4.0 · Salud de los agentes para el panel de Mi inbox y el mapa en vivo.

Distingue, con señales objetivas y que se limpian solas:

- ``sin_saldo``: el agente no puede seguir por límite de consumo (cuota mensual de tokens de la
  empresa agotada, ``LlmQuotaExceeded`` en su último ciclo, presupuesto de turnos agotado o
  respuesta 429/quota del proveedor).
- ``bloqueado``: un problema técnico le impide terminar (MCP caído o sin configurar, credencial
  caducada, error de transporte o fallo del motor en su último ciclo). Se basa en el **último**
  resultado de cada tool: en cuanto la misma tool responde bien, o un ciclo posterior termina,
  el bloqueo desaparece.
- ``terminado``: su último ciclo terminó hace poco y no tiene trabajo pendiente.

Los avisos «problema» que escribe el propio agente con ``notificar_usuario`` no bloquean: son
dudas de negocio y se quedaban abiertos aunque el problema ya estuviera resuelto.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

QUOTA_RE = re.compile(
    r"LlmQuotaExceeded|tokens de IA de su plan|presupuesto de turnos|insufficient_quota|quota|"
    r"rate.?limit|\b429\b|billing",
    re.I,
)
TECH_RE = re.compile(
    r"connect|connection|refused|unreachable|timed? ?out|timeout|no responde|ca[ií]d|"
    r"\b50[0234]\b|\b40[13]\b|unauthori[sz]ed|forbidden|no est[aá] autorizad|no ha conectado|"
    r"credencial|token (?:caducad|inv[aá]lid|expir)|invalid_grant|expired|"
    r"no tiene configurad|sin configurar|not configured|no est[aá] activ|"
    r"ssl|certificate|name or service|getaddrinfo|dns|servidor mcp|mcp server|"
    r"GoogleNoAutorizado|ModuleNotFoundError|Traceback",
    re.I,
)
WINDOW = timedelta(hours=24)
RUN_WINDOW = timedelta(hours=72)
DONE_WINDOW = timedelta(hours=3)


def _short(text: str | None, n: int = 160) -> str:
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() + "Z" if d else None


def tenant_quota_reason(db: Session) -> str | None:
    """Mensaje si la empresa ha agotado su cuota mensual de tokens; ``None`` si puede seguir."""
    try:
        from app.services.llm.llm_router import LlmQuotaExceeded, check_quota

        check_quota(db)
    except LlmQuotaExceeded as exc:
        return str(exc)
    except Exception:  # noqa: BLE001 - la salud nunca rompe el panel
        return None
    return None


def agent_health(db: Session, agent_ids: list[Any]) -> dict[str, dict[str, Any]]:
    """{agent_id: {"salud": "sin_saldo"|"bloqueado"|"terminado", "motivo": str, "desde": iso}}."""
    from app.models.agent_run import (
        RUN_STATUS_COMPLETED,
        RUN_STATUS_ESCALATED,
        RUN_STATUS_FAILED,
        AgentRun,
        AgentRunStep,
    )

    if not agent_ids:
        return {}
    out: dict[str, dict[str, Any]] = {}
    now = datetime.utcnow()

    quota = tenant_quota_reason(db)
    if quota:
        return {str(a): {"salud": "sin_saldo", "motivo": _short(quota), "desde": None} for a in agent_ids}

    # Último ciclo de cada agente (ventana de 72 h).
    runs = (
        db.query(AgentRun)
        .filter(AgentRun.agent_id.in_(agent_ids), AgentRun.updated_at >= now - RUN_WINDOW)
        .order_by(AgentRun.created_at.desc())
        .limit(1000)
        .all()
    )
    last_run: dict[str, AgentRun] = {}
    last_ok: dict[str, datetime] = {}
    run_agent: dict[str, str] = {}
    for r in runs:
        aid = str(r.agent_id)
        run_agent[str(r.id)] = aid
        last_run.setdefault(aid, r)
        if r.status == RUN_STATUS_COMPLETED:
            t = r.finished_at or r.updated_at
            if t and t > last_ok.get(aid, datetime.min):
                last_ok[aid] = t

    for aid, r in last_run.items():
        when = r.finished_at or r.updated_at
        if r.status == RUN_STATUS_FAILED:
            err = r.last_error or "el ciclo falló"
            salud = "sin_saldo" if QUOTA_RE.search(err) else "bloqueado"
            out[aid] = {"salud": salud, "motivo": _short(f"Último ciclo: {err}"), "desde": _iso(when)}
        elif r.status == RUN_STATUS_ESCALATED:
            reason = str((r.waiting_on or {}).get("reason") or "")
            if QUOTA_RE.search(reason):
                out[aid] = {"salud": "sin_saldo", "motivo": _short(f"Límite de consumo: {reason}"), "desde": _iso(when)}
        elif r.status == RUN_STATUS_COMPLETED and when and now - when <= DONE_WINDOW:
            out[aid] = {"salud": "terminado", "motivo": _short(r.summary or "Ciclo terminado"), "desde": _iso(when)}

    # Último resultado de cada tool por agente (24 h): fallo técnico sin éxito posterior = bloqueo.
    run_ids = [r.id for r in runs]
    if run_ids:
        steps = (
            db.query(AgentRunStep)
            .filter(AgentRunStep.run_id.in_(run_ids), AgentRunStep.kind == "tool_call",
                    AgentRunStep.created_at >= now - WINDOW)
            .order_by(AgentRunStep.created_at.desc())
            .limit(3000)
            .all()
        )
        seen: set[tuple[str, str]] = set()
        for s in steps:
            aid = run_agent.get(str(s.run_id))
            d = s.detail or {}
            tool = str(d.get("tool") or "")
            if not aid or not tool or (aid, tool) in seen:
                continue
            seen.add((aid, tool))
            if d.get("ok", True):
                continue
            err = str(d.get("error") or s.title or "")
            if s.created_at <= last_ok.get(aid, datetime.min):
                continue  # un ciclo posterior terminó bien
            if out.get(aid, {}).get("salud") in ("sin_saldo", "bloqueado"):
                continue
            if QUOTA_RE.search(err):
                out[aid] = {"salud": "sin_saldo", "motivo": _short(f"{tool}: {err}"), "desde": _iso(s.created_at)}
            elif TECH_RE.search(err):
                out[aid] = {"salud": "bloqueado", "motivo": _short(f"{tool}: {err}"), "desde": _iso(s.created_at)}
    return out
