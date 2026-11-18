"""mcp-ic-crm · posición relativa: oportunidades ganadas y perdidas del cliente
frente a cada competidor (HubSpot, solo lectura y agregado). Sin contactos.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta

from icshared import config
from icshared.ctx import tenant_tool
from icshared.http import client
from icshared.run import arrancar, servidor
from icshared.store import Grafo
from icshared.vig import Barrido, asegurar_entidad, competidores, registrar

mcp = servidor("ic-crm", 8140, "Ganadas/perdidas frente a competidores desde el CRM del cliente (HubSpot, lectura).")


def _token(cwp_ctx) -> str:
    t = config.secreto("IC_HUBSPOT_TOKEN")
    if not t:
        raise RuntimeError("falta IC_HUBSPOT_TOKEN (app privada de HubSpot con crm.objects.deals.read)")
    return t


def deals(cwp_ctx, dias: int) -> list[dict]:
    conf = config.vigilancia(cwp_ctx).get("crm") or {}
    prop_comp = conf.get("propiedad_competidor", "competidor")
    prop_motivo = conf.get("propiedad_motivo", "closed_lost_reason")
    ganada, perdida = conf.get("etapa_ganada", "closedwon"), conf.get("etapa_perdida", "closedlost")
    desde = int((datetime.now(UTC) - timedelta(days=dias)).timestamp() * 1000)
    body = {"filterGroups": [{"filters": [{"propertyName": "closedate", "operator": "GTE", "value": desde},
                                          {"propertyName": "dealstage", "operator": "IN", "values": [ganada, perdida]}]}],
            "properties": ["amount", "closedate", "dealstage", prop_comp, prop_motivo], "limit": 100}
    out, after = [], None
    for _ in range(20):
        if after:
            body["after"] = after
        j = client().post("https://api.hubapi.com/crm/v3/objects/deals/search", json=body,
                          headers={"Authorization": f"Bearer {_token(cwp_ctx)}"}).json()
        for d in j.get("results", []):
            p = d.get("properties", {})
            out.append({"resultado": "ganada" if p.get("dealstage") == ganada else "perdida",
                        "importe": float(p.get("amount") or 0), "fecha": (p.get("closedate") or "")[:10],
                        "competidor": (p.get(prop_comp) or "").strip() or None, "motivo": (p.get(prop_motivo) or "").strip() or None})
        after = (j.get("paging") or {}).get("next", {}).get("after")
        if not after:
            break
    return out


def agregar(ds: list[dict]) -> dict:
    por = defaultdict(lambda: {"ganadas": 0, "perdidas": 0, "importe_perdido": 0.0, "motivos": Counter()})
    for d in ds:
        k = d["competidor"] or "(sin competidor)"
        if d["resultado"] == "ganada":
            por[k]["ganadas"] += 1
        else:
            por[k]["perdidas"] += 1
            por[k]["importe_perdido"] += d["importe"]
            if d["motivo"]:
                por[k]["motivos"][d["motivo"]] += 1
    out = {}
    for k, v in por.items():
        tot = v["ganadas"] + v["perdidas"]
        out[k] = {**v, "motivos": dict(v["motivos"].most_common(5)), "tasa_victoria": round(v["ganadas"] / tot, 3) if tot else None}
    return out


@mcp.tool()
@tenant_tool
def crm_posicion(dias: int = 90, cwp_ctx: dict | None = None) -> dict:
    """Tasa de victoria, importe perdido y motivos de pérdida por competidor. [lectura]"""
    ds = deals(cwp_ctx, dias)
    return {"oportunidades": len(ds), "por_competidor": agregar(ds)}


@mcp.tool()
@tenant_tool
def crm_barrido(cwp_ctx: dict | None = None) -> dict:
    """Barrido semanal: registra como evento interno la tasa de victoria a 90 días frente a
    cada competidor vigilado (sirve de evidencia en el boletín). [interna]"""
    g, b = Grafo(cwp_ctx), Barrido("crm")
    try:
        ag = agregar(deals(cwp_ctx, 90))
    except Exception as e:
        b.error("CRM", e)
        return b.resultado()
    hoy = date.today()
    for comp in competidores(cwp_ctx):
        v = next((x for k, x in ag.items() if k.lower() in [comp["nombre"].lower(), *[a.lower() for a in comp.get("alias") or []]]), None)
        if not v or v["tasa_victoria"] is None:
            continue
        b.evento(registrar(g, cwp_ctx, capa="interno", tipo="otro", entidad_id=asegurar_entidad(g, comp), fuente="CRM",
                           titulo=f"Frente a {comp['nombre']}: {v['ganadas']} ganadas / {v['perdidas']} perdidas a 90 días "
                                  f"(victoria {v['tasa_victoria']:.0%})",
                           datos=v, clave_dedupe=f"crm|{comp['nombre']}|{hoy:%Y-%W}"))
    return b.resultado()


if __name__ == "__main__":
    arrancar(mcp)
