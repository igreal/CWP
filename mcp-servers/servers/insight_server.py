#!/usr/bin/env python3
"""MCP insight · CWP10 G7 — predicciones y telemetría de gobierno para agentes.

Los números los materializa el worker (governance_service.materialize_insights);
este MCP solo lee la API interna del backend — nunca entrena ni calcula en caliente.

Tools (todas de lectura):
- insight_quota(agente): previsión de consumo de tokens del agente (14d → 30d).
- insight_cost(agente): coste real y previsto en euros.
- insight_risk(agente): risk_score operativo actual y si está bloqueado.
- insight_all(agente): todo lo disponible del agente.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared.tenant_ctx import tenant_slug, tenant_tool

CWP_API = os.getenv("CWP_API", "http://backend:8000")
INTERNAL_TOKEN = os.getenv("CWP_INTERNAL_TOKEN", "")

mcp = FastMCP("mcp-insight", host="0.0.0.0", port=int(os.getenv("MCP_INSIGHT_PORT", "8135")))


def _api(path: str, params: dict) -> dict:
    qs = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    req = urllib.request.Request(
        f"{CWP_API}/api/internal/gobierno{path}?{qs}",
        headers={"X-CWP-Internal": INTERNAL_TOKEN},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return {"error": e.code, "detail": e.read()[:300].decode(errors="replace")}
    except Exception as exc:  # noqa: BLE001
        return {"error": "conexion", "detail": str(exc)}


def _insight(agente: str, kind: str | None = None) -> str:
    tenant = tenant_slug()
    if not tenant:
        return json.dumps({"error": "sin_contexto", "detail": "sin tenant en cwp_ctx"}, ensure_ascii=False)
    data = _api("/insight", {"tenant": tenant, "agent": agente, "kind": kind})
    return json.dumps(data, ensure_ascii=False)


@mcp.tool(name="insight_quota")
@tenant_tool
def insight_quota(agente: str) -> str:
    """Previsión de consumo de tokens del agente (media 14d → proyección 30d).
    Útil para saber si un agente va a pasar de su cuota antes de lanzarlo."""
    return _insight(agente, "quota_forecast")


@mcp.tool(name="insight_cost")
@tenant_tool
def insight_cost(agente: str) -> str:
    """Coste real (14 días) y previsto (30 días) del agente, en euros."""
    return _insight(agente, "cost_forecast")


@mcp.tool(name="insight_risk")
@tenant_tool
def insight_risk(agente: str) -> str:
    """risk_score operativo del agente y si su release está bloqueada.
    Sobre el umbral de la empresa → release congelada hasta re-gate firmado."""
    return _insight(agente, "risk_trend")


@mcp.tool(name="insight_all")
@tenant_tool
def insight_all(agente: str) -> str:
    """Todos los insights materializados del agente."""
    return _insight(agente)


if __name__ == "__main__":
    mcp.run(transport="sse")
