"""mcp-ic-mercado · presión comercial de la competencia: anuncios activos
(Biblioteca de Anuncios de Meta, cobertura completa en la UE por la DSA),
ranking de dominios (Tranco) y cuota de voz en buscadores (DataForSEO, opcional).
"""
from __future__ import annotations

from collections import Counter
from urllib.parse import urlparse

from icshared import config
from icshared.ctx import tenant_tool
from icshared.http import client, sha256
from icshared.run import arrancar, servidor
from icshared.store import Grafo
from icshared.vig import (
    Barrido,
    competidores,
    guardar_json,
    por_competidor,
    registrar,
    sector,
    snapshot_json,
)

mcp = servidor("ic-mercado", 8137, "Anuncios activos (Meta), ranking web (Tranco) y cuota de voz SEO (DataForSEO).")


def meta_ads(page_ids: list[str] | None = None, terminos: str | None = None, paises: list[str] | None = None) -> list[dict]:
    token = config.secreto("IC_META_ADS_TOKEN")
    if not token:
        raise RuntimeError("falta IC_META_ADS_TOKEN (cuenta verificada en la Biblioteca de Anuncios de Meta)")
    params = {"access_token": token, "ad_reached_countries": str(paises or ["ES"]).replace("'", '"'),
              "ad_active_status": "ACTIVE", "limit": 200, "ad_type": "ALL",
              "fields": "id,ad_creation_time,ad_delivery_start_time,ad_creative_bodies,ad_creative_link_titles,"
                        "page_id,page_name,publisher_platforms,languages"}
    if page_ids:
        params["search_page_ids"] = ",".join(page_ids)
    if terminos:
        params["search_terms"] = terminos
    j = client().get("https://graph.facebook.com/v21.0/ads_archive", params=params).json()
    return [{"id": a["id"], "pagina": a.get("page_name"), "inicio": a.get("ad_delivery_start_time"),
             "titulos": (a.get("ad_creative_link_titles") or [])[:2], "textos": [t[:300] for t in (a.get("ad_creative_bodies") or [])[:2]],
             "plataformas": a.get("publisher_platforms"),
             "url": f"https://www.facebook.com/ads/library/?id={a['id']}"} for a in j.get("data", [])]


def tranco(dominio: str) -> int | None:
    j = client().get(f"https://tranco-list.eu/api/ranks/domain/{dominio}").json()
    ranks = j.get("ranks") or []
    return ranks[0]["rank"] if ranks else None


def serp(keyword: str, ubicacion: int = 2724, idioma: str = "es") -> list[str]:
    user, pwd = config.secreto("IC_DATAFORSEO_LOGIN"), config.secreto("IC_DATAFORSEO_PASSWORD")
    if not (user and pwd):
        raise RuntimeError("faltan IC_DATAFORSEO_LOGIN / IC_DATAFORSEO_PASSWORD (servicio de pago, opcional)")
    r = client().post("https://api.dataforseo.com/v3/serp/google/organic/live/regular", auth=(user, pwd),
                      json=[{"keyword": keyword, "location_code": ubicacion, "language_code": idioma, "depth": 20}])
    items = ((r.json().get("tasks") or [{}])[0].get("result") or [{}])[0].get("items") or []
    return [urlparse(i.get("url", "")).hostname or "" for i in items if i.get("type") == "organic"]


@mcp.tool()
@tenant_tool
def anuncios_activos(page_ids: list[str] | None = None, terminos: str | None = None,
                     paises: list[str] | None = None, cwp_ctx: dict | None = None) -> dict:
    """Anuncios activos en Meta por páginas o términos, en los países indicados (ISO2). [lectura]"""
    a = meta_ads(page_ids, terminos, paises)
    return {"n": len(a), "anuncios": a[:100]}


@mcp.tool()
@tenant_tool
def ranking_web(dominios: list[str], cwp_ctx: dict | None = None) -> dict:
    """Posición de cada dominio en la lista Tranco (popularidad web, menor es mejor). [lectura]"""
    return {"ranking": {d: tranco(d) for d in dominios[:30]}}


@mcp.tool()
@tenant_tool
def cuota_voz_seo(keywords: list[str] | None = None, cwp_ctx: dict | None = None) -> dict:
    """Cuota de voz orgánica (top 20 de Google) de cada dominio vigilado para un conjunto de
    búsquedas. Determinista: % de posiciones ocupadas, ponderado por posición. [lectura]"""
    sec = sector(cwp_ctx)
    keywords = keywords or sec.get("keywords_seo", [])
    doms = {d: c["nombre"] for c in competidores(cwp_ctx) for d in ((c.get("ids") or {}).get("dominios") or [(c.get("ids") or {}).get("dominio")]) if d}
    for d in (config.vigilancia(cwp_ctx).get("empresa_propia") or {}).get("dominios", []):
        doms[d] = "(propia)"
    puntos: Counter = Counter()
    for k in keywords[:50]:
        for pos, host in enumerate(serp(k), 1):
            for d, nombre in doms.items():
                if host == d or host.endswith("." + d):
                    puntos[nombre] += 1 / pos
    total = sum(puntos.values()) or 1
    return {"keywords": len(keywords), "cuota": {k: round(v / total, 3) for k, v in puntos.most_common()}}


@mcp.tool()
@tenant_tool
def mercado_barrido(cwp_ctx: dict | None = None) -> dict:
    """Barrido: campañas nuevas en Meta por competidor (variación de anuncios activos y
    creatividades nuevas) y cambios de ranking Tranco ≥ 20 %. [interna]"""
    g, b = Grafo(cwp_ctx), Barrido("mercado")

    def fn(comp, eid, conf):
        if conf.get("meta_page_ids") and config.secreto("IC_META_ADS_TOKEN"):
            ads = meta_ads(conf["meta_page_ids"], None, conf.get("paises"))
            clave = f"ads:{eid}"
            prev = snapshot_json(g, clave)
            guardar_json(g, clave, sorted(a["id"] for a in ads))
            if prev is not None:
                nuevos = [a for a in ads if a["id"] not in set(prev)]
                if len(nuevos) >= 3 or (prev and len(ads) >= 1.5 * len(prev)):
                    mensajes = Counter(t for a in nuevos for t in a["titulos"]).most_common(5)
                    b.evento(registrar(g, cwp_ctx, capa="publicidad", tipo="campana_ads", entidad_id=eid,
                                       url=nuevos[0]["url"] if nuevos else None, fuente="Meta Ad Library",
                                       titulo=f"{comp['nombre']}: {len(nuevos)} anuncios nuevos ({len(prev)} → {len(ads)} activos)",
                                       datos={"mensajes": mensajes, "muestra": nuevos[:5]},
                                       clave_dedupe=f"ads|{eid}|{sha256('|'.join(sorted(a['id'] for a in nuevos)))}"))
        ids = comp.get("ids") or {}
        for d in ids.get("dominios") or [ids.get("dominio")]:
            if not d or not conf.get("tranco", True):
                continue
            r = tranco(d)
            clave = f"tranco:{d}"
            prev = snapshot_json(g, clave)
            guardar_json(g, clave, r)
            if prev and r and abs(r - prev) / prev >= 0.2:
                b.evento(registrar(g, cwp_ctx, capa="mercado", tipo="otro", entidad_id=eid, url="https://tranco-list.eu/query",
                                   fuente="Tranco", titulo=f"{comp['nombre']}: ranking web {prev} → {r} ({d})",
                                   clave_dedupe=f"tranco|{d}|{r}"))

    por_competidor(cwp_ctx, g, b, "mercado", fn)
    return b.resultado()


if __name__ == "__main__":
    arrancar(mcp)
