"""mcp-ic-innovacion · señales de innovación: patentes (EPO OPS), publicaciones
científicas (OpenAlex) y versiones de software (GitHub releases).
"""
from __future__ import annotations

import time
from datetime import date, timedelta

from icshared import config
from icshared.ctx import tenant_tool
from icshared.http import client
from icshared.run import arrancar, servidor
from icshared.store import Grafo
from icshared.vig import Barrido, por_competidor, registrar

mcp = servidor("ic-innovacion", 8133, "Patentes (EPO), publicaciones (OpenAlex) y releases (GitHub).")

_token: dict = {"v": None, "exp": 0.0}


def _epo_token() -> str:
    if _token["v"] and time.time() < _token["exp"]:
        return _token["v"]
    key, sec = config.secreto("IC_EPO_KEY"), config.secreto("IC_EPO_SECRET")
    if not (key and sec):
        raise RuntimeError("faltan IC_EPO_KEY / IC_EPO_SECRET (registro gratuito en developers.epo.org)")
    r = client().post("https://ops.epo.org/3.2/auth/accesstoken", auth=(key, sec),
                      data={"grant_type": "client_credentials"})
    j = r.json()
    _token.update(v=j["access_token"], exp=time.time() + int(j.get("expires_in", 1200)) - 60)
    return _token["v"]


def _docs(nodo):
    if isinstance(nodo, dict):
        if "@country" in nodo and "@doc-number" in nodo:
            yield nodo
        for v in nodo.values():
            yield from _docs(v)
    elif isinstance(nodo, list):
        for v in nodo:
            yield from _docs(v)


def _titulo(doc: dict) -> str:
    t = (doc.get("bibliographic-data") or {}).get("invention-title")
    t = t if isinstance(t, list) else [t] if t else []
    for lang in ("es", "en", "fr", "de"):
        for x in t:
            if isinstance(x, dict) and x.get("@lang") == lang:
                return x.get("$", "")
    return (t[0] or {}).get("$", "") if t and isinstance(t[0], dict) else ""


@mcp.tool()
@tenant_tool
def patentes_buscar(solicitante: str, dias: int = 30, cwp_ctx: dict | None = None) -> dict:
    """Publicaciones de patentes de un solicitante en los últimos días (EPO OPS, CQL). [lectura]"""
    desde = (date.today() - timedelta(days=dias)).strftime("%Y%m%d")
    q = f'pa="{solicitante}" and pd>={desde}'
    r = client().get("https://ops.epo.org/3.2/rest-services/published-data/search/biblio",
                     params={"q": q, "Range": "1-50"},
                     headers={"Authorization": f"Bearer {_epo_token()}", "Accept": "application/json"})
    out = []
    for d in _docs(r.json()):
        num = f"{d['@country']}{d['@doc-number']}{d.get('@kind', '')}"
        out.append({"numero": num, "titulo": _titulo(d),
                    "url": f"https://worldwide.espacenet.com/patent/search?q=pn%3D{d['@country']}{d['@doc-number']}"})
    return {"consulta": q, "n": len(out), "patentes": out}


@mcp.tool()
@tenant_tool
def publicaciones_buscar(texto: str | None = None, ror: str | None = None, dias: int = 60,
                         cwp_ctx: dict | None = None) -> dict:
    """Trabajos científicos recientes por texto o institución (ROR) en OpenAlex. Sin autores. [lectura]"""
    filtros = [f"from_publication_date:{date.today() - timedelta(days=dias)}"]
    if ror:
        filtros.append(f"institutions.ror:{ror}")
    params = {"filter": ",".join(filtros), "per-page": 50, "sort": "publication_date:desc"}
    if texto:
        params["search"] = texto
    if config.secreto("IC_CONTACT_EMAIL"):
        params["mailto"] = config.secreto("IC_CONTACT_EMAIL")
    r = client().get("https://api.openalex.org/works", params=params)
    out = [{"id": w["id"], "titulo": w.get("display_name"), "fecha": w.get("publication_date"),
            "url": w.get("doi") or w["id"], "citas": w.get("cited_by_count", 0)} for w in r.json().get("results", [])]
    return {"n": len(out), "trabajos": out}


@mcp.tool()
@tenant_tool
def releases_github(repo: str, limite: int = 10, cwp_ctx: dict | None = None) -> dict:
    """Últimas versiones publicadas de un repositorio público (org/repo). [lectura]"""
    headers = {"Accept": "application/vnd.github+json"}
    if config.secreto("IC_GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {config.secreto('IC_GITHUB_TOKEN')}"
    r = client().get(f"https://api.github.com/repos/{repo}/releases", params={"per_page": limite}, headers=headers)
    return {"repo": repo, "releases": [{"tag": x["tag_name"], "nombre": x.get("name"), "fecha": x.get("published_at"),
                                        "url": x["html_url"], "notas": (x.get("body") or "")[:800]} for x in r.json()]}


@mcp.tool()
@tenant_tool
def innovacion_barrido(dias: int = 7, cwp_ctx: dict | None = None) -> dict:
    """Barrido: patentes, publicaciones y releases de cada competidor configurado. [interna]"""
    g, b = Grafo(cwp_ctx), Barrido("innovacion")

    def fn(comp, eid, conf):
        if conf.get("solicitante_patentes") and config.secreto("IC_EPO_KEY"):
            for p in patentes_buscar(conf["solicitante_patentes"], dias)["patentes"]:
                b.evento(registrar(g, cwp_ctx, capa="innovacion", tipo="patente", entidad_id=eid, url=p["url"],
                                   fuente="EPO OPS", titulo=f"{comp['nombre']}: patente {p['numero']} «{p['titulo'][:140]}»",
                                   clave_dedupe=f"epo|{p['numero']}"))
        for ror in conf.get("ror", []):
            for w in publicaciones_buscar(None, ror, dias)["trabajos"]:
                b.evento(registrar(g, cwp_ctx, capa="innovacion", tipo="otro", entidad_id=eid, url=w["url"],
                                   fuente="OpenAlex", titulo=f"{comp['nombre']} publica «{str(w['titulo'])[:160]}»",
                                   ts=f"{w['fecha']}T00:00:00+00:00" if w["fecha"] else None, clave_dedupe=f"openalex|{w['id']}"))
        for repo in conf.get("github", []):
            for rel in releases_github(repo, 5)["releases"]:
                if rel["fecha"] and rel["fecha"][:10] >= str(date.today() - timedelta(days=dias)):
                    b.evento(registrar(g, cwp_ctx, capa="innovacion", tipo="release", entidad_id=eid, url=rel["url"],
                                       fuente="GitHub", ts=rel["fecha"], resumen=rel["notas"][:500],
                                       titulo=f"{comp['nombre']}: {repo} {rel['tag']}", clave_dedupe=f"gh|{repo}|{rel['tag']}"))

    por_competidor(cwp_ctx, g, b, "innovacion", fn)
    return b.resultado()


if __name__ == "__main__":
    arrancar(mcp)
