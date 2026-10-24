"""mcp-ic-talento · ofertas de empleo de la competencia desde las APIs públicas de
sus ATS (Greenhouse, Lever, Workable, SmartRecruiters) o su página de empleo.
Se agregan por función y ubicación: la contratación anticipa la estrategia.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import UTC, datetime, timedelta

from icshared.ctx import tenant_tool
from icshared.http import client
from icshared.run import arrancar, servidor
from icshared.store import Grafo, ahora
from icshared.vig import (
    Barrido,
    guardar_json,
    por_competidor,
    registrar,
    snapshot_json,
    umbral,
)

mcp = servidor("ic-talento", 8134, "Ofertas de empleo públicas de competidores, agregadas por función.")

FUNCIONES = {
    "ia_datos": r"\b(machine learning|ml|ia|ai|llm|mlops|bi)\b|data scien|datos|analytic|inteligencia artificial",
    "ingenieria": r"\b(engineer|ingenier|developer|desarrollador|backend|frontend|devops|sre|software|cloud|arquitect)",
    "producto": r"\b(product manager|producto|ux|ui|diseñ|designer)",
    "ventas": r"\b(sales|ventas|account executive|comercial|key account|kam|business develop|sdr|bdr)",
    "marketing": r"\b(marketing|growth|seo|content|brand|comunicaci)",
    "operaciones": r"\b(operaci|operations|logístic|supply|customer success|soporte|support|atención)",
    "finanzas_legal": r"\b(financ|contab|account(ant|ing)|legal|abogad|compliance|risk|riesgo|fiscal)",
    "personas": r"\b(hr|rrhh|recursos humanos|talent|people)",
}


def funcion(titulo: str, departamento: str = "") -> str:
    t = f"{titulo} {departamento}".lower()
    for f, rx in FUNCIONES.items():
        if re.search(rx, t):
            return f
    return "otras"


def ofertas(proveedor: str, cuenta: str) -> list[dict]:
    c = client()
    if proveedor == "greenhouse":
        j = c.get(f"https://boards-api.greenhouse.io/v1/boards/{cuenta}/jobs").json()
        return [{"id": str(x["id"]), "titulo": x["title"], "ubicacion": (x.get("location") or {}).get("name", ""),
                 "departamento": "", "url": x.get("absolute_url"), "fecha": x.get("updated_at")} for x in j.get("jobs", [])]
    if proveedor == "lever":
        j = c.get(f"https://api.lever.co/v0/postings/{cuenta}", params={"mode": "json"}).json()
        return [{"id": x["id"], "titulo": x["text"], "ubicacion": (x.get("categories") or {}).get("location", ""),
                 "departamento": (x.get("categories") or {}).get("team", ""), "url": x.get("hostedUrl"),
                 "fecha": datetime.fromtimestamp(x.get("createdAt", 0) / 1000, UTC).isoformat()} for x in j]
    if proveedor == "workable":
        j = c.get(f"https://apply.workable.com/api/v1/widget/accounts/{cuenta}").json()
        return [{"id": x["shortcode"], "titulo": x["title"], "ubicacion": f"{x.get('city', '')} {x.get('country', '')}".strip(),
                 "departamento": x.get("department", ""), "url": x.get("url"), "fecha": x.get("published_on")} for x in j.get("jobs", [])]
    if proveedor == "smartrecruiters":
        j = c.get(f"https://api.smartrecruiters.com/v1/companies/{cuenta}/postings", params={"limit": 100}).json()
        return [{"id": x["id"], "titulo": x["name"], "ubicacion": (x.get("location") or {}).get("city", ""),
                 "departamento": (x.get("department") or {}).get("label", ""), "url": f"https://jobs.smartrecruiters.com/{cuenta}/{x['id']}",
                 "fecha": x.get("releasedDate")} for x in j.get("content", [])]
    raise ValueError(f"proveedor ATS no soportado: {proveedor}")


@mcp.tool()
@tenant_tool
def ofertas_ats(proveedor: str, cuenta: str, cwp_ctx: dict | None = None) -> dict:
    """Ofertas abiertas de una empresa en su ATS público (greenhouse|lever|workable|
    smartrecruiters), con función inferida por reglas. [lectura]"""
    o = ofertas(proveedor, cuenta)
    for x in o:
        x["funcion"] = funcion(x["titulo"], x["departamento"])
    return {"n": len(o), "por_funcion": dict(Counter(x["funcion"] for x in o)), "ofertas": o[:150]}


@mcp.tool()
@tenant_tool
def talento_resumen(entidad_id: str, cwp_ctx: dict | None = None) -> dict:
    """Historial de altas de ofertas de un competidor por función (últimas capturas). [lectura]"""
    g = Grafo(cwp_ctx)
    hist = snapshot_json(g, f"talento:hist:{entidad_id}") or []
    return {"entidad_id": entidad_id, "historial": hist[-12:]}


@mcp.tool()
@tenant_tool
def talento_barrido(cwp_ctx: dict | None = None) -> dict:
    """Barrido: ofertas nuevas por competidor y función. Si una función suma en 30 días
    más altas que el umbral (por defecto 5) registra «contratacion_masiva». [interna]"""
    g, b = Grafo(cwp_ctx), Barrido("talento")
    tope = int(umbral(cwp_ctx, "contratacion_masiva", 5))

    def fn(comp, eid, conf):
        actual = {x["id"]: x for x in ofertas(conf["proveedor"], conf["cuenta"])}
        clave = f"talento:{conf['proveedor']}:{conf['cuenta']}"
        antes = snapshot_json(g, clave)
        guardar_json(g, clave, sorted(actual))
        if antes is None:
            return
        nuevas = [actual[i] for i in actual if i not in set(antes)]
        for x in nuevas:
            x["funcion"] = funcion(x["titulo"], x["departamento"])
        hist = snapshot_json(g, f"talento:hist:{eid}") or []
        hist.append({"fecha": ahora(), "abiertas": len(actual), "nuevas": dict(Counter(x["funcion"] for x in nuevas)),
                     "cerradas": len(set(antes) - set(actual))})
        guardar_json(g, f"talento:hist:{eid}", hist[-60:])
        limite = (datetime.now(UTC) - timedelta(days=30)).isoformat()
        acumulado: Counter = Counter()
        for h in hist:
            if h["fecha"] >= limite:
                acumulado.update(h["nuevas"])
        for f, n in acumulado.items():
            if n >= tope and f != "otras":
                ejemplos = [x["titulo"] for x in nuevas if x["funcion"] == f][:6]
                b.evento(registrar(g, cwp_ctx, capa="talento", tipo="contratacion_masiva", entidad_id=eid,
                                   url=next((x["url"] for x in nuevas if x["funcion"] == f), None), fuente=f"ATS {conf['proveedor']}",
                                   titulo=f"{comp['nombre']}: {n} ofertas nuevas de {f.replace('_', '/')} en 30 días",
                                   datos={"funcion": f, "n_30d": n, "abiertas": len(actual), "ejemplos": ejemplos,
                                          "ubicaciones": dict(Counter(x["ubicacion"] for x in nuevas if x["funcion"] == f))},
                                   clave_dedupe=f"talento|{eid}|{f}|{datetime.now(UTC):%Y-%W}"))

    por_competidor(cwp_ctx, g, b, "ats", fn)
    return b.resultado()


if __name__ == "__main__":
    arrancar(mcp)
