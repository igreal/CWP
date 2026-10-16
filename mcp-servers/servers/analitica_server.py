#!/usr/bin/env python3
"""MCP Analítica web · Google Analytics 4 (Data API) y Google Search Console de subacuatico.com.

OAuth con el perfil «medios» (token-medios.json, ``./cwp-mac.sh google-autorizar-medios``).
Variables: GA4_PROPERTY_ID (número de la propiedad), GSC_SITE («sc-domain:subacuatico.com» o
«https://www.subacuatico.com/»), GA4_EVENTO_AFILIADO (evento de clic en enlaces de afiliado;
por defecto «click» filtrado por enlaces /ir/ y dominios de afiliación).

Gobierno recomendado en CWP: todas read.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared import google_client as G
from shared import subacuatico as S
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("Analitica", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_ANALITICA_PORT", "8124")))

AFILIADOS_RE = os.getenv("GA4_REGEX_AFILIADO", r"/ir/|amazon\.|amzn\.to|awin1\.com|tradeinn|booking\.com|getyourguide|civitatis|liveaboard")


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _err(exc: Exception) -> str:
    if isinstance(exc, G.GoogleNoAutorizado) or "HttpError" in type(exc).__name__:
        return _json(G.error_payload(exc))
    return _json(S.error_payload(exc))


def fechas(desde: str, hasta: str) -> tuple[str, str]:
    """AAAA-MM-DD, o atajos: «hoy», «ayer», «7d», «28d», «90d»."""
    hoy = date.today()

    def uno(v: str, por_defecto: date) -> str:
        v = (v or "").strip().lower()
        if not v:
            return por_defecto.isoformat()
        if v == "hoy":
            return hoy.isoformat()
        if v == "ayer":
            return (hoy - timedelta(days=1)).isoformat()
        m = re.match(r"^(\d+)d$", v)
        if m:
            return (hoy - timedelta(days=int(m.group(1)))).isoformat()
        return date.fromisoformat(v).isoformat()

    return uno(desde, hoy - timedelta(days=28)), uno(hasta, hoy - timedelta(days=1))


def _propiedad() -> str:
    pid = os.getenv("GA4_PROPERTY_ID", "").strip()
    if not pid:
        raise RuntimeError("Falta GA4_PROPERTY_ID en .env.mac (Administrar → Detalles de la propiedad).")
    return f"properties/{pid}"


def _sitio() -> str:
    s = os.getenv("GSC_SITE", "").strip()
    if not s:
        raise RuntimeError("Falta GSC_SITE en .env.mac (p. ej. sc-domain:subacuatico.com).")
    return s


def filas_ga4(resp: dict[str, Any]) -> list[dict[str, Any]]:
    dims = [d["name"] for d in resp.get("dimensionHeaders", [])]
    mets = [m["name"] for m in resp.get("metricHeaders", [])]
    out = []
    for r in resp.get("rows", []):
        f = {d: v["value"] for d, v in zip(dims, r.get("dimensionValues", []))}
        for m, v in zip(mets, r.get("metricValues", [])):
            try:
                f[m] = float(v["value"]) if "." in v["value"] else int(v["value"])
            except ValueError:
                f[m] = v["value"]
        out.append(f)
    return out


def _ga4(cuerpo: dict[str, Any]) -> dict[str, Any]:
    return G.service("analyticsdata", "v1beta").properties().runReport(property=_propiedad(), body=cuerpo).execute()


def _filtro_ruta(ruta: str) -> dict[str, Any]:
    return {"filter": {"fieldName": "pagePath", "stringFilter": {"matchType": "CONTAINS", "value": ruta}}}


@mcp.tool(name="ga4_informe")
@tenant_tool
def ga4_informe(desde: str = "28d", hasta: str = "ayer", dimensiones: str = "pagePath",
                metricas: str = "screenPageViews,activeUsers,averageSessionDuration,engagementRate",
                filtro_ruta: str = "", limite: int = 50) -> str:
    """Informe libre de GA4. dimensiones/metricas: nombres de la Data API separados por comas
    (p. ej. date, sessionDefaultChannelGroup, pagePath, deviceCategory · screenPageViews, sessions,
    activeUsers, userEngagementDuration, eventCount, keyEvents). filtro_ruta: parte de la URL."""
    try:
        d, h = fechas(desde, hasta)
        cuerpo: dict[str, Any] = {"dateRanges": [{"startDate": d, "endDate": h}],
                                  "dimensions": [{"name": x.strip()} for x in dimensiones.split(",") if x.strip()],
                                  "metrics": [{"name": x.strip()} for x in metricas.split(",") if x.strip()],
                                  "limit": max(1, min(int(limite or 50), 1000)),
                                  "orderBys": [{"metric": {"metricName": metricas.split(",")[0].strip()}, "desc": True}]}
        if filtro_ruta:
            cuerpo["dimensionFilter"] = _filtro_ruta(filtro_ruta)
        r = _ga4(cuerpo)
        return _json({"ok": True, "desde": d, "hasta": h, "filas": filas_ga4(r), "total_filas": r.get("rowCount", 0)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="ga4_paginas")
@tenant_tool
def ga4_paginas(desde: str = "7d", hasta: str = "ayer", limite: int = 30) -> str:
    """Páginas más vistas con usuarios, tiempo de interacción medio y tasa de interacción."""
    return ga4_informe(desde, hasta, "pagePath,pageTitle", "screenPageViews,activeUsers,userEngagementDuration,engagementRate",
                       "", limite)


@mcp.tool(name="ga4_fuentes")
@tenant_tool
def ga4_fuentes(desde: str = "28d", hasta: str = "ayer", filtro_ruta: str = "") -> str:
    """Sesiones por canal de captación (Organic Search, Organic Social, Direct, Referral, Email…)."""
    return ga4_informe(desde, hasta, "sessionDefaultChannelGroup,sessionSource", "sessions,activeUsers,engagementRate",
                       filtro_ruta, 50)


@mcp.tool(name="ga4_clics_afiliados")
@tenant_tool
def ga4_clics_afiliados(desde: str = "28d", hasta: str = "ayer", limite: int = 100) -> str:
    """Clics salientes a enlaces de afiliado por página y enlace (evento GA4_EVENTO_AFILIADO, por
    defecto «click» de medición mejorada filtrado por /ir/ y dominios de afiliación)."""
    try:
        d, h = fechas(desde, hasta)
        evento = os.getenv("GA4_EVENTO_AFILIADO", "click")
        cuerpo = {"dateRanges": [{"startDate": d, "endDate": h}],
                  "dimensions": [{"name": "pagePath"}, {"name": "linkUrl"}], "metrics": [{"name": "eventCount"}],
                  "dimensionFilter": {"andGroup": {"expressions": [
                      {"filter": {"fieldName": "eventName", "stringFilter": {"matchType": "EXACT", "value": evento}}},
                      {"filter": {"fieldName": "linkUrl", "stringFilter": {"matchType": "FULL_REGEXP", "value": f".*({AFILIADOS_RE}).*"}}}]}},
                  "limit": max(1, min(int(limite or 100), 1000)),
                  "orderBys": [{"metric": {"metricName": "eventCount"}, "desc": True}]}
        filas = filas_ga4(_ga4(cuerpo))
        return _json({"ok": True, "desde": d, "hasta": h, "clics": filas, "total": sum(f.get("eventCount", 0) for f in filas)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="ga4_tiempo_real")
@tenant_tool
def ga4_tiempo_real() -> str:
    """Usuarios activos en los últimos 30 minutos por página."""
    try:
        r = G.service("analyticsdata", "v1beta").properties().runRealtimeReport(property=_propiedad(), body={
            "dimensions": [{"name": "unifiedScreenName"}], "metrics": [{"name": "activeUsers"}], "limit": 20}).execute()
        return _json({"ok": True, "filas": filas_ga4(r)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


def _gsc(cuerpo: dict[str, Any]) -> list[dict[str, Any]]:
    r = G.service("searchconsole", "v1").searchanalytics().query(siteUrl=_sitio(), body=cuerpo).execute()
    dims = cuerpo.get("dimensions", [])
    out = []
    for row in r.get("rows", []):
        f = dict(zip(dims, row.get("keys", [])))
        f.update({"clics": row.get("clicks"), "impresiones": row.get("impressions"),
                  "ctr": round(row.get("ctr", 0) * 100, 2), "posicion": round(row.get("position", 0), 1)})
        out.append(f)
    return out


@mcp.tool(name="gsc_consultas")
@tenant_tool
def gsc_consultas(desde: str = "28d", hasta: str = "3d", pagina: str = "", dimensiones: str = "query", limite: int = 50) -> str:
    """Search Console: búsquedas de Google con clics, impresiones, CTR y posición media. dimensiones:
    query, page, country, device, date. pagina: URL o parte de ella para filtrar. Search Console tiene
    2-3 días de retraso."""
    try:
        d, h = fechas(desde, hasta)
        cuerpo: dict[str, Any] = {"startDate": d, "endDate": h, "dimensions": [x.strip() for x in dimensiones.split(",") if x.strip()],
                                  "rowLimit": max(1, min(int(limite or 50), 1000))}
        if pagina:
            cuerpo["dimensionFilterGroups"] = [{"filters": [{"dimension": "page", "operator": "contains", "expression": pagina}]}]
        return _json({"ok": True, "desde": d, "hasta": h, "filas": _gsc(cuerpo)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


def oportunidades(filas: list[dict[str, Any]], min_impresiones: int = 50) -> list[dict[str, Any]]:
    """«Striking distance»: posiciones 5-20 con impresiones, o CTR bajo para su posición."""
    out = []
    for f in filas:
        if f["impresiones"] < min_impresiones:
            continue
        motivo = None
        if 5 <= f["posicion"] <= 20:
            motivo = "posición 5-20: mejorar contenido y enlazado interno"
        elif f["posicion"] < 5 and f["ctr"] < 3:
            motivo = "buena posición y CTR bajo: reescribir título y meta descripción"
        if motivo:
            out.append({**f, "motivo": motivo})
    return sorted(out, key=lambda x: -x["impresiones"])


@mcp.tool(name="gsc_oportunidades")
@tenant_tool
def gsc_oportunidades(desde: str = "28d", hasta: str = "3d", min_impresiones: int = 50) -> str:
    """Búsquedas y páginas con potencial (posición 5-20 o CTR bajo): ideas para el backlog y actualizaciones."""
    try:
        d, h = fechas(desde, hasta)
        filas = _gsc({"startDate": d, "endDate": h, "dimensions": ["query", "page"], "rowLimit": 1000})
        return _json({"ok": True, "desde": d, "hasta": h, "oportunidades": oportunidades(filas, int(min_impresiones or 50))[:60]})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="metricas_pieza")
@tenant_tool
def metricas_pieza(url: str, desde: str = "28d", hasta: str = "ayer") -> str:
    """Resumen de una pieza del blog: GA4 (vistas, usuarios, interacción, clics de afiliado) y Search
    Console (clics, impresiones, posición) para su URL."""
    try:
        ruta = urlparse(url).path or url
        d, h = fechas(desde, hasta)
        ga = filas_ga4(_ga4({"dateRanges": [{"startDate": d, "endDate": h}], "dimensions": [{"name": "pagePath"}],
                              "metrics": [{"name": "screenPageViews"}, {"name": "activeUsers"}, {"name": "userEngagementDuration"},
                                          {"name": "engagementRate"}], "dimensionFilter": _filtro_ruta(ruta), "limit": 5}))
        sc: list[dict[str, Any]] = []
        try:
            sc = _gsc({"startDate": d, "endDate": h, "dimensions": ["query"], "rowLimit": 15,
                       "dimensionFilterGroups": [{"filters": [{"dimension": "page", "operator": "contains", "expression": ruta}]}]})
        except Exception as exc:  # noqa: BLE001
            sc = [{"error": str(exc)}]
        return _json({"ok": True, "ruta": ruta, "desde": d, "hasta": h, "ga4": ga, "busquedas": sc})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


if __name__ == "__main__":
    mcp.run(transport="sse")
