"""mcp-ic-web · cambios en webs de la competencia: mensaje, producto, precios y
URLs nuevas (sitemaps). Lectura pública con robots.txt; sin login.
"""
from __future__ import annotations

import difflib
import json
import re
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from icshared.ctx import tenant_tool
from icshared.http import FuenteNoPermitida, client, sha256
from icshared.run import arrancar, servidor
from icshared.store import Grafo
from icshared.vig import Barrido, guardar_json, por_competidor, registrar, snapshot_json

mcp = servidor("ic-web", 8130, "Detecta cambios en páginas públicas de competidores: textos, "
               "precios (schema.org y patrones de €) y URLs nuevas.")

PRECIO = re.compile(r"(\d{1,3}(?:[.\s]\d{3})*(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)\s?(?:€|EUR)", re.IGNORECASE)


def texto_visible(html: str) -> str:
    tree = HTMLParser(html)
    for sel in ("script", "style", "noscript", "svg", "nav", "footer", "header", "form", "iframe"):
        for n in tree.css(sel):
            n.decompose()
    body = tree.body or tree.root
    txt = body.text(separator="\n") if body else ""
    lineas = [re.sub(r"\s+", " ", l).strip() for l in txt.splitlines()]
    return "\n".join(l for l in lineas if len(l) > 2)


def precios(html: str) -> dict[str, float]:
    """Precios por producto: JSON-LD schema.org Offer; si no, patrones de € por línea."""
    out: dict[str, float] = {}
    tree = HTMLParser(html)
    for n in tree.css('script[type="application/ld+json"]'):
        try:
            data = json.loads(n.text() or "null")
        except json.JSONDecodeError:
            continue
        pila = data if isinstance(data, list) else [data]
        while pila:
            d = pila.pop()
            if isinstance(d, dict):
                if d.get("@graph"):
                    pila += d["@graph"]
                if d.get("@type") in ("Product", "Service", "Offer", "AggregateOffer") or "offers" in d:
                    nombre = d.get("name") or d.get("sku") or "producto"
                    ofertas = d.get("offers") or d
                    ofertas = ofertas if isinstance(ofertas, list) else [ofertas]
                    for o in ofertas:
                        p = o.get("price") or o.get("lowPrice") if isinstance(o, dict) else None
                        if p is not None:
                            try:
                                out[str(nombre)[:80]] = float(str(p).replace(",", "."))
                            except ValueError:
                                pass
            elif isinstance(d, list):
                pila += d
    if out:
        return out
    for linea in texto_visible(html).splitlines():
        m = PRECIO.search(linea)
        if m and len(linea) < 140:
            v = m.group(1).replace(" ", "").replace(".", "").replace(",", ".") if "," in m.group(1) else m.group(1).replace(" ", "")
            try:
                clave = PRECIO.sub("", linea).strip(" :-·|")[:80] or f"linea:{linea[:40]}"
                out.setdefault(clave, float(v))
            except ValueError:
                pass
    return out


def _diff(a: str, b: str, max_lineas: int = 60) -> dict:
    sa, sb = a.splitlines(), b.splitlines()
    añadidas = [l for l in sb if l not in set(sa)]
    quitadas = [l for l in sa if l not in set(sb)]
    ratio = difflib.SequenceMatcher(None, a, b).ratio()
    return {"similitud": round(ratio, 3), "añadidas": añadidas[:max_lineas], "quitadas": quitadas[:max_lineas],
            "n_añadidas": len(añadidas), "n_quitadas": len(quitadas)}


def vigilar_url(g: Grafo, cwp_ctx, url: str, entidad_id: str | None, tipo: str = "mensaje",
                umbral_cambio: float = 0.98) -> dict:
    html = client().get(url).text
    if tipo == "precios":
        actual = precios(html)
        clave = f"precios:{url}"
        antes = snapshot_json(g, clave)
        guardar_json(g, clave, actual)
        if antes is None:
            return {"url": url, "estado": "linea_base", "precios": actual}
        cambios = []
        for k, v in actual.items():
            if k in antes and antes[k] and abs(v - antes[k]) / antes[k] >= 0.005:
                cambios.append({"producto": k, "antes": antes[k], "despues": v,
                                "delta_pct": round((v - antes[k]) / antes[k] * 100, 2)})
        nuevos = [k for k in actual if k not in antes]
        retirados = [k for k in antes if k not in actual]
        evs = []
        if cambios:
            subidas = sum(c["delta_pct"] > 0 for c in cambios)
            evs.append(registrar(g, cwp_ctx, capa="web", tipo="cambio_precio", entidad_id=entidad_id, url=url,
                                 fuente=urlparse(url).hostname, titulo=f"{len(cambios)} cambios de precio ({subidas} subidas) en {urlparse(url).path or '/'}",
                                 datos={"cambios": cambios}, captura_hash=sha256(json.dumps(actual, sort_keys=True)),
                                 clave_dedupe=f"precio|{url}|{sha256(json.dumps(actual, sort_keys=True))}"))
        if nuevos:
            evs.append(registrar(g, cwp_ctx, capa="web", tipo="producto_nuevo", entidad_id=entidad_id, url=url,
                                 fuente=urlparse(url).hostname, titulo=f"{len(nuevos)} referencias nuevas con precio",
                                 datos={"nuevos": {k: actual[k] for k in nuevos[:30]}},
                                 clave_dedupe=f"nuevos|{url}|{sha256('|'.join(sorted(nuevos)))}"))
        if retirados:
            evs.append(registrar(g, cwp_ctx, capa="web", tipo="producto_retirado", entidad_id=entidad_id, url=url,
                                 fuente=urlparse(url).hostname, titulo=f"{len(retirados)} referencias retiradas",
                                 datos={"retirados": retirados[:30]},
                                 clave_dedupe=f"retirados|{url}|{sha256('|'.join(sorted(retirados)))}"))
        return {"url": url, "estado": "cambios" if evs else "sin_cambios", "eventos": evs}
    texto = texto_visible(html)
    h = sha256(texto)
    prev = g.snapshot_ultimo(url)
    g.snapshot_guardar(url, h, texto)
    if not prev:
        return {"url": url, "estado": "linea_base", "caracteres": len(texto)}
    if prev["hash"] == h:
        return {"url": url, "estado": "sin_cambios"}
    d = _diff(prev["texto"], texto)
    if d["similitud"] >= umbral_cambio and d["n_añadidas"] < 3:
        return {"url": url, "estado": "cambio_menor", "diff": d}
    ev = registrar(g, cwp_ctx, capa="web", tipo="producto_nuevo" if tipo == "producto" else "cambio_mensaje",
                   entidad_id=entidad_id, url=url, fuente=urlparse(url).hostname, captura_hash=h,
                   titulo=f"Cambio en {urlparse(url).netloc}{urlparse(url).path} ({d['n_añadidas']} líneas nuevas)",
                   resumen=" | ".join(d["añadidas"][:5])[:600], datos={"diff": d}, clave_dedupe=f"web|{url}|{h}")
    return {"url": url, "estado": "cambio", "evento": ev, "diff": d}


def sitemap_urls(dominio: str, limite: int = 5000) -> set[str]:
    base = dominio if dominio.startswith("http") else f"https://{dominio}"
    pendientes, vistos, urls = [urljoin(base, "/sitemap.xml")], set(), set()
    while pendientes and len(vistos) < 20 and len(urls) < limite:
        sm = pendientes.pop()
        vistos.add(sm)
        try:
            root = ET.fromstring(client().get(sm).content)
        except Exception:
            continue
        for el in root.iter():
            if el.tag.endswith("loc") and el.text:
                loc = el.text.strip()
                if loc.endswith(".xml") or loc.endswith(".xml.gz"):
                    if loc not in vistos and not loc.endswith(".gz"):
                        pendientes.append(loc)
                else:
                    urls.add(loc)
    return urls


@mcp.tool()
@tenant_tool
def fuente_verificar(url: str, cwp_ctx: dict | None = None) -> dict:
    """Comprueba si una URL puede leerse (términos de uso, robots.txt, sin login). [lectura]"""
    ok, motivo = client().permitido(url)
    return {"url": url, "permitido": ok, "motivo": motivo}


@mcp.tool()
@tenant_tool
def web_vigilar(url: str, entidad_id: str | None = None, tipo: str = "mensaje",
                cwp_ctx: dict | None = None) -> dict:
    """Compara una página con su última captura y registra el cambio en el grafo.
    tipo: mensaje|producto|precios. La primera vez crea la línea base. [interna]"""
    try:
        return vigilar_url(Grafo(cwp_ctx), cwp_ctx, url, entidad_id, tipo)
    except FuenteNoPermitida as e:
        return {"ok": False, "error": f"fuente no permitida: {e}"}


@mcp.tool()
@tenant_tool
def web_texto(url: str, max_caracteres: int = 8000, cwp_ctx: dict | None = None) -> dict:
    """Texto visible actual de una página pública (para leer un cambio en contexto). [lectura]"""
    try:
        return {"url": url, "texto": texto_visible(client().get(url).text)[:max_caracteres]}
    except FuenteNoPermitida as e:
        return {"ok": False, "error": f"fuente no permitida: {e}"}


@mcp.tool()
@tenant_tool
def sitemap_novedades(dominio: str, entidad_id: str | None = None, cwp_ctx: dict | None = None) -> dict:
    """URLs nuevas y retiradas del sitemap de un dominio desde el último barrido. [interna]"""
    g = Grafo(cwp_ctx)
    actual = sitemap_urls(dominio)
    clave = f"sitemap:{dominio}"
    antes = set(snapshot_json(g, clave) or [])
    guardar_json(g, clave, sorted(actual))
    if not antes:
        return {"dominio": dominio, "estado": "linea_base", "urls": len(actual)}
    nuevas, retiradas = sorted(actual - antes), sorted(antes - actual)
    ev = None
    if nuevas:
        secciones: dict[str, int] = {}
        for u in nuevas:
            s = "/" + (urlparse(u).path.strip("/").split("/") or [""])[0]
            secciones[s] = secciones.get(s, 0) + 1
        ev = registrar(g, cwp_ctx, capa="web", tipo="url_nueva", entidad_id=entidad_id, url=f"https://{dominio}",
                       fuente=dominio, titulo=f"{len(nuevas)} URLs nuevas en {dominio}",
                       datos={"secciones": secciones, "muestra": nuevas[:50], "retiradas": len(retiradas)},
                       clave_dedupe=f"sitemap|{dominio}|{sha256('|'.join(nuevas))}")
    return {"dominio": dominio, "nuevas": len(nuevas), "retiradas": len(retiradas), "muestra": nuevas[:30], "evento": ev}


@mcp.tool()
@tenant_tool
def web_barrido(cwp_ctx: dict | None = None) -> dict:
    """Barrido completo de vigilancia.yaml → competidores[].web (urls y sitemap). Registra
    eventos y devuelve solo el resumen. Pensado para tareas programadas. [interna]"""
    g, b = Grafo(cwp_ctx), Barrido("web")

    def fn(comp, eid, conf):
        for u in conf.get("urls", []):
            try:
                r = vigilar_url(g, cwp_ctx, u["url"], eid, u.get("tipo", "mensaje"))
                for ev in r.get("eventos", []) + ([r["evento"]] if r.get("evento") else []):
                    b.evento(ev)
            except Exception as e:
                b.error(u["url"], e)
        if conf.get("sitemap"):
            ids = comp.get("ids") or {}
            for dom in ids.get("dominios") or [ids.get("dominio")]:
                if dom:
                    try:
                        r = sitemap_novedades(dom, eid, cwp_ctx)
                        if r.get("evento"):
                            b.evento(r["evento"])
                    except Exception as e:
                        b.error(dom, e)

    por_competidor(cwp_ctx, g, b, "web", fn)
    return b.resultado()


if __name__ == "__main__":
    arrancar(mcp)
