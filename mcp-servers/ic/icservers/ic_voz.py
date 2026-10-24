"""mcp-ic-voz · voz del cliente de la competencia: reseñas de App Store y Google
(Places API). Se descartan autores; se agregan temas y valoraciones por reglas.
"""
from __future__ import annotations

import re
from collections import Counter

from icshared import config
from icshared.ctx import tenant_tool
from icshared.http import client, sha256
from icshared.run import arrancar, servidor
from icshared.store import Grafo
from icshared.vig import (
    Barrido,
    guardar_json,
    por_competidor,
    registrar,
    snapshot_json,
    umbral,
)

mcp = servidor("ic-voz", 8135, "Reseñas públicas de competidores (App Store, Google), anonimizadas y agregadas por tema.")

TEMAS = {
    "precio": r"\b(precio|caro|cara|tarifa|subida|cobr|factura|coste)",
    "atencion": r"\b(atenci|soporte|servicio al cliente|no contestan|teléfono|chat|esper)",
    "entrega": r"\b(entrega|envío|retraso|llegó|pedido|repartidor)",
    "calidad": r"\b(calidad|roto|defect|funciona mal|falla)",
    "app": r"\b(app|aplicaci|actualizaci|bug|error|se cierra|cuelga|login)",
    "fraude_confianza": r"\b(estafa|fraude|engaño|no devuelven|reembolso)",
}


def tema(texto: str) -> list[str]:
    t = (texto or "").lower()
    return [k for k, rx in TEMAS.items() if re.search(rx, t)] or ["otros"]


def anonimizar(texto: str) -> str:
    texto = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", texto or "")
    return re.sub(r"\+?\d[\d\s.-]{7,}\d", "[número]", texto)


def appstore(app_id: str, pais: str = "es") -> list[dict]:
    j = client().get(f"https://itunes.apple.com/{pais}/rss/customerreviews/page=1/id={app_id}/sortby=mostrecent/json").json()
    out = []
    entradas = j.get("feed", {}).get("entry") or []
    entradas = entradas if isinstance(entradas, list) else [entradas]
    for e in (x for x in entradas if "im:rating" in x):
        try:
            out.append({"id": e["id"]["label"], "nota": int(e["im:rating"]["label"]),
                        "texto": anonimizar(f"{e['title']['label']}. {e['content']['label']}")[:600],
                        "fecha": e.get("updated", {}).get("label")})
        except (KeyError, ValueError):
            continue
    return out


def google(place_id: str) -> dict:
    key = config.secreto("IC_GOOGLE_PLACES_KEY")
    if not key:
        raise RuntimeError("falta IC_GOOGLE_PLACES_KEY")
    j = client().get(f"https://places.googleapis.com/v1/places/{place_id}",
                     headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": "displayName,rating,userRatingCount,reviews",
                              "Accept-Language": "es"}).json()
    resenas = [{"id": sha256(r.get("name", "") + r.get("publishTime", ""))[:16], "nota": r.get("rating"),
                "texto": anonimizar((r.get("text") or {}).get("text", ""))[:600], "fecha": r.get("publishTime")}
               for r in j.get("reviews", [])]
    return {"nota": j.get("rating"), "n": j.get("userRatingCount"), "resenas": resenas}


def agregado(resenas: list[dict]) -> dict:
    if not resenas:
        return {"n": 0}
    neg = [r for r in resenas if (r.get("nota") or 5) <= 2]
    temas_neg = Counter(t for r in neg for t in tema(r["texto"]))
    return {"n": len(resenas), "nota_media": round(sum(r["nota"] or 0 for r in resenas) / len(resenas), 2),
            "pct_negativas": round(len(neg) / len(resenas), 3), "temas_negativos": dict(temas_neg.most_common())}


@mcp.tool()
@tenant_tool
def resenas_app(app_id: str, pais: str = "es", cwp_ctx: dict | None = None) -> dict:
    """Reseñas recientes de una app de iOS (anonimizadas) y su agregado por temas. [lectura]"""
    r = appstore(app_id, pais)
    return {"agregado": agregado(r), "muestra": r[:30]}


@mcp.tool()
@tenant_tool
def resenas_google(place_id: str, cwp_ctx: dict | None = None) -> dict:
    """Nota, nº de reseñas y últimas reseñas (anonimizadas) de un lugar de Google. [lectura]"""
    return google(place_id)


@mcp.tool()
@tenant_tool
def voz_barrido(cwp_ctx: dict | None = None) -> dict:
    """Barrido: reseñas nuevas por competidor; registra «resena_patron» si sube el peso de
    las negativas en un tema por encima del umbral y cambios de nota en Google. [interna]"""
    g, b = Grafo(cwp_ctx), Barrido("voz")
    salto = umbral(cwp_ctx, "resenas_negativas_salto", 0.10)

    def fn(comp, eid, conf):
        for app in conf.get("appstore", []):
            clave = f"voz:app:{app}"
            prev = snapshot_json(g, clave) or {"ids": [], "agregado": {}}
            res = appstore(str(app), conf.get("pais", "es"))
            nuevas = [r for r in res if r["id"] not in set(prev["ids"])]
            ag = agregado(res)
            guardar_json(g, clave, {"ids": [r["id"] for r in res], "agregado": ag})
            if not prev["ids"] or len(nuevas) < 5:
                continue
            pa = prev["agregado"].get("pct_negativas", 0)
            if ag["pct_negativas"] - pa >= salto:
                top = next(iter(ag["temas_negativos"]), "otros")
                b.evento(registrar(g, cwp_ctx, capa="voz", tipo="resena_patron", entidad_id=eid,
                                   url=f"https://apps.apple.com/{conf.get('pais', 'es')}/app/id{app}", fuente="App Store",
                                   titulo=f"{comp['nombre']}: negativas del {pa:.0%} al {ag['pct_negativas']:.0%} (tema: {top})",
                                   datos={"antes": prev["agregado"], "ahora": ag, "muestra": [r["texto"][:200] for r in nuevas if r["nota"] <= 2][:5]},
                                   clave_dedupe=f"voz|app|{app}|{sha256('|'.join(r['id'] for r in nuevas))}"))
        for pid in conf.get("google_places", []):
            if not config.secreto("IC_GOOGLE_PLACES_KEY"):
                break
            clave = f"voz:google:{pid}"
            prev = snapshot_json(g, clave)
            act = google(pid)
            guardar_json(g, clave, {"nota": act["nota"], "n": act["n"]})
            if prev and act["nota"] is not None and prev.get("nota") is not None and abs(act["nota"] - prev["nota"]) >= 0.1:
                b.evento(registrar(g, cwp_ctx, capa="voz", tipo="resena_patron", entidad_id=eid,
                                   url=f"https://www.google.com/maps/place/?q=place_id:{pid}", fuente="Google",
                                   titulo=f"{comp['nombre']}: nota en Google {prev['nota']} → {act['nota']}",
                                   datos={"antes": prev, "ahora": {"nota": act["nota"], "n": act["n"]}},
                                   clave_dedupe=f"voz|google|{pid}|{act['nota']}|{act['n']}"))

    por_competidor(cwp_ctx, g, b, "voz", fn)
    return b.resultado()


if __name__ == "__main__":
    arrancar(mcp)
