"""mcp-ic-medios · prensa y medios: GDELT (noticias globales en 65 idiomas) y
fuentes RSS/Atom (salas de prensa, blogs, pódcasts). Solo titular, medio, fecha
y enlace: nunca se guarda el cuerpo de un artículo.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from urllib.parse import urlparse

from icshared.ctx import tenant_tool
from icshared.http import client
from icshared.run import arrancar, servidor
from icshared.store import Grafo
from icshared.vig import Barrido, asegurar_entidad, competidores, registrar, sector

mcp = servidor("ic-medios", 8136, "Noticias (GDELT) y fuentes RSS de competidores y del sector.")


def gdelt(consulta: str, horas: int = 24, idioma: str | None = None, maximo: int = 75) -> list[dict]:
    q = consulta + (f" sourcelang:{idioma}" if idioma else "")
    r = client().get("https://api.gdeltproject.org/api/v2/doc/doc",
                     params={"query": q, "mode": "artlist", "format": "json", "maxrecords": maximo,
                             "timespan": f"{horas}h", "sort": "datedesc"})
    try:
        arts = r.json().get("articles", [])
    except ValueError:  # GDELT responde texto si la consulta es inválida
        raise ValueError(r.text[:200])
    return [{"titulo": a.get("title"), "url": a.get("url"), "medio": a.get("domain"), "idioma": a.get("language"),
             "fecha": a.get("seendate"), "pais": a.get("sourcecountry")} for a in arts]


def rss(url: str) -> list[dict]:
    root = ET.fromstring(client().get(url).content)
    out = []
    for it in root.iter():
        tag = it.tag.rsplit("}", 1)[-1]
        if tag not in ("item", "entry"):
            continue
        d = {c.tag.rsplit("}", 1)[-1]: c for c in it}
        link = d.get("link")
        href = (link.get("href") or link.text) if link is not None else None
        out.append({"titulo": (d["title"].text or "").strip() if "title" in d else "", "url": (href or "").strip(),
                    "fecha": next((d[k].text for k in ("pubDate", "updated", "published") if k in d and d[k].text), None),
                    "medio": urlparse(url).hostname})
    return out[:100]


@mcp.tool()
@tenant_tool
def noticias_buscar(consulta: str, horas: int = 24, idioma: str | None = None, cwp_ctx: dict | None = None) -> dict:
    """Noticias recientes en GDELT (sintaxis GDELT: frases entre comillas, OR, -exclusión;
    idioma: spanish|english|portuguese|french…). [lectura]"""
    a = gdelt(consulta, horas, idioma)
    return {"n": len(a), "articulos": a}


@mcp.tool()
@tenant_tool
def rss_leer(url: str, cwp_ctx: dict | None = None) -> dict:
    """Entradas de un feed RSS/Atom público. [lectura]"""
    return {"entradas": rss(url)}


@mcp.tool()
@tenant_tool
def medios_barrido(horas: int = 24, cwp_ctx: dict | None = None) -> dict:
    """Barrido: noticias de cada competidor (consulta GDELT propia o su nombre entre
    comillas), feeds RSS de competidores y del sector. [interna]"""
    g, b, sec = Grafo(cwp_ctx), Barrido("medios"), sector(cwp_ctx)
    for comp in competidores(cwp_ctx):
        conf = comp.get("medios") or {}
        try:
            eid = asegurar_entidad(g, comp)
            for a in gdelt(conf.get("consulta") or f'"{comp["nombre"]}"', horas, conf.get("idioma")):
                b.evento(registrar(g, cwp_ctx, capa="medios", tipo="noticia", entidad_id=eid, url=a["url"],
                                   fuente=a["medio"] or "GDELT", titulo=str(a["titulo"])[:280], clave_dedupe=f"url|{a['url']}"))
            for f in conf.get("rss", []):
                for e in rss(f)[:20]:
                    b.evento(registrar(g, cwp_ctx, capa="medios", tipo="noticia", entidad_id=eid, url=e["url"],
                                       fuente=e["medio"], titulo=e["titulo"][:280], clave_dedupe=f"url|{e['url']}"))
        except Exception as ex:
            b.error(comp.get("nombre", "?"), ex)
    for f in sec.get("rss", []):
        try:
            for e in rss(f)[:20]:
                b.evento(registrar(g, cwp_ctx, capa="medios", tipo="noticia", url=e["url"], fuente=e["medio"],
                                   titulo=e["titulo"][:280], clave_dedupe=f"url|{e['url']}"))
        except Exception as ex:
            b.error(f, ex)
    if sec.get("gdelt_consulta"):
        try:
            for a in gdelt(sec["gdelt_consulta"], horas):
                b.evento(registrar(g, cwp_ctx, capa="medios", tipo="noticia", url=a["url"], fuente=a["medio"] or "GDELT",
                                   titulo=str(a["titulo"])[:280], clave_dedupe=f"url|{a['url']}"))
        except Exception as ex:
            b.error("GDELT sector", ex)
    return b.resultado()


if __name__ == "__main__":
    arrancar(mcp)
