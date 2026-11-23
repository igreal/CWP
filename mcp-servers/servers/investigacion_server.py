#!/usr/bin/env python3
"""MCP Investigación · radar de temas y verificación para Subacuático.

- Qué publica la competencia (RSS de webs y medios de buceo, lista en INV_FUENTES_RSS).
- Qué busca la gente (autocompletado de Google en español) y de qué habla (Reddit).
- Lectura de páginas web (texto limpio) y búsqueda web (Brave Search, si hay BRAVE_API_KEY).
- Verificación de especies marinas: WoRMS (nombre válido) y GBIF (registros por país).
- Wikipedia en español como contexto general (nunca como fuente única).

Gobierno recomendado en CWP: todas read.
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
from mcp.server.fastmcp import FastMCP
from shared import subacuatico as S
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("Investigacion", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_INVESTIGACION_PORT", "8127")))
_TRANSPORT: httpx.BaseTransport | None = None
UA = "Mozilla/5.0 (compatible; SubacuaticoResearch/1.0; +https://www.subacuatico.com)"

FUENTES_POR_DEFECTO = [
    "https://www.deeperblue.com/feed/",
    "https://www.scubadiving.com/rss.xml",
    "https://blog.padi.com/feed/",
    "https://divemagazine.com/feed",
    "https://scubadiverlife.com/feed/",
]


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _get(url: str, params: dict | None = None, headers: dict | None = None, timeout: float = 25) -> httpx.Response:
    with httpx.Client(timeout=timeout, follow_redirects=True, transport=_TRANSPORT,
                      headers={"User-Agent": UA, "Accept-Language": "es-ES,es;q=0.9,en;q=0.6", **(headers or {})}) as c:
        r = c.get(url, params=params)
        if r.status_code == 429:  # Reddit y otros limitan; un reintento suele bastar
            time.sleep(3)
            r = c.get(url, params=params)
    r.raise_for_status()
    return r


def fuentes() -> list[str]:
    raw = os.getenv("INV_FUENTES_RSS", "").strip()
    return [u.strip() for u in raw.split(",") if u.strip()] if raw else FUENTES_POR_DEFECTO


def _texto(el: ET.Element | None) -> str:
    return (el.text or "").strip() if el is not None else ""


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _find(it: ET.Element, *names: str) -> ET.Element | None:
    for c in it:
        if _local(c.tag) in names:
            return c
    return None


def parse_feed(xml: str, fuente: str) -> list[dict[str, Any]]:
    """RSS 2.0 o Atom → [{titulo, url, fecha, resumen, fuente}].
    Tolera cualquier espacio de nombres (content:encoded, dc:*, media:*)."""
    root = ET.fromstring(xml)
    items = [it for it in root.iter() if _local(it.tag) in ("item", "entry")]
    out = []
    for it in items:
        links = [c for c in it if _local(c.tag) == "link"]
        url = next((_texto(l) for l in links if _texto(l)), "")
        if not url:
            url = next((l.get("href", "") for l in links if l.get("href") and l.get("rel", "alternate") in ("alternate", "")), "")
        if not url and links:
            url = links[0].get("href", "")
        fecha = _texto(_find(it, "pubDate")) or _texto(_find(it, "published")) or _texto(_find(it, "updated"))
        try:
            f = parsedate_to_datetime(fecha).date().isoformat() if "," in fecha else fecha[:10]
        except (TypeError, ValueError):
            f = fecha[:10]
        resumen = _texto(_find(it, "description")) or _texto(_find(it, "summary")) or _texto(_find(it, "content", "encoded"))
        out.append({"titulo": html.unescape(_texto(_find(it, "title"))), "url": url, "fecha": f,
                    "resumen": re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", resumen))).strip()[:280], "fuente": fuente})
    return out


@mcp.tool(name="inv_competencia_rss")
@tenant_tool
def inv_competencia_rss(max_por_fuente: int = 10, filtro: str = "", fuentes_rss: str = "") -> str:
    """Últimos artículos de webs y medios de referencia. fuentes_rss: URLs de feeds RSS/Atom separadas
    por comas (máximo 10; las de la skill o KB-REFERENTES de tu departamento); si se omite, las de
    INV_FUENTES_RSS. filtro: palabra a buscar en el título. Sirve para detectar temas, no para copiar."""
    resultados, errores = [], []
    propias = [u.strip() for u in (fuentes_rss or "").split(",") if u.strip()]
    if any(not u.startswith(("http://", "https://")) for u in propias):
        return _json({"ok": False, "error": "fuentes_rss: solo URLs http(s) separadas por comas"})
    for u in propias[:10] or fuentes():
        try:
            items = parse_feed(_get(u).text, urlparse(u).hostname or u)[: max(1, min(int(max_por_fuente or 10), 30))]
            if filtro:
                items = [i for i in items if filtro.lower() in i["titulo"].lower()]
            resultados += items
        except Exception as exc:  # noqa: BLE001
            errores.append({"fuente": u, "error": str(exc)[:160]})
    resultados.sort(key=lambda x: x.get("fecha") or "", reverse=True)
    return _json({"ok": True, "articulos": resultados, "errores": errores})


@mcp.tool(name="inv_autocompletar")
@tenant_tool
def inv_autocompletar(consulta: str, expandir: bool = True) -> str:
    """Búsquedas que sugiere Google en español para una consulta («mejor ordenador de buceo», «bucear
    en …»). expandir=true añade variantes con a-z y preguntas (qué, cómo, cuál, dónde, cuándo)."""
    try:
        semillas = [consulta]
        if expandir:
            semillas += [f"{p} {consulta}" for p in ("qué", "cómo", "cuál", "dónde", "cuándo", "mejor")]
            semillas += [f"{consulta} {l}" for l in "abcdefghilmnoprstv"]
        vistas: dict[str, int] = {}
        for s in semillas:
            try:
                r = _get("https://suggestqueries.google.com/complete/search",
                         params={"client": "firefox", "hl": "es", "gl": "es", "q": s}, timeout=10)
                for i, sug in enumerate(r.json()[1]):
                    vistas[sug] = min(vistas.get(sug, 99), i)
            except Exception:  # noqa: BLE001
                continue
        orden = sorted(vistas, key=lambda k: (vistas[k], k))
        return _json({"ok": True, "consulta": consulta, "sugerencias": orden[:120]})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="inv_reddit")
@tenant_tool
def inv_reddit(subreddit: str = "scuba", orden: str = "top", periodo: str = "week", max_resultados: int = 25) -> str:
    """Hilos más votados de Reddit (scuba, scubadiving, underwaterphotography, freediving, buceo).
    orden: top, hot, new · periodo (para top): day, week, month, year. Dudas reales de buceadores.
    Usa el feed RSS de Reddit (la API .json responde 403 sin OAuth)."""
    try:
        if not re.match(r"^[A-Za-z0-9_]{2,30}$", subreddit):
            raise ValueError("subreddit no válido")
        if orden not in {"top", "hot", "new", "rising"}:
            orden = "top"
        params = {"t": periodo} if orden == "top" else None
        r = _get(f"https://www.reddit.com/r/{subreddit}/{orden}/.rss", params=params)
        hilos = [{"titulo": i["titulo"], "votos": None, "comentarios": None,
                  "url": i["url"], "fecha": i["fecha"], "texto": i["resumen"][:300]}
                 for i in parse_feed(r.text, f"r/{subreddit}")[: max(1, min(int(max_resultados or 25), 100))]]
        return _json({"ok": True, "subreddit": subreddit, "hilos": hilos})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


def extraer_texto(h: str) -> tuple[str, str]:
    titulo = re.search(r"<title[^>]*>(.*?)</title>", h, re.DOTALL | re.IGNORECASE)
    h = re.sub(r"<(script|style|noscript|svg|nav|footer|header|form)[^>]*>.*?</\1>", " ", h, flags=re.DOTALL | re.IGNORECASE)
    h = re.sub(r"<(br|/p|/h\d|/li|/tr)>", "\n", h, flags=re.IGNORECASE)
    t = html.unescape(re.sub(r"<[^>]+>", " ", h))
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n\n", t)
    return (html.unescape(titulo.group(1).strip()) if titulo else ""), t.strip()


@mcp.tool(name="inv_leer_web")
@tenant_tool
def inv_leer_web(url: str, max_caracteres: int = 15000) -> str:
    """Texto limpio de una página web para documentarse (fuentes oficiales, fichas técnicas de fabricantes,
    normativa, estudios). Cita siempre la URL; no copies frases (reescribe y atribuye)."""
    try:
        if not url.startswith(("http://", "https://")):
            raise ValueError("URL no válida")
        r = _get(url)
        if "html" not in r.headers.get("content-type", "html"):
            return _json({"ok": True, "url": str(r.url), "tipo": r.headers.get("content-type"), "texto": r.text[:2000]})
        titulo, texto = extraer_texto(r.text)
        n = max(1000, min(int(max_caracteres or 15000), 60000))
        return _json({"ok": True, "url": str(r.url), "titulo": titulo, "texto": texto[:n], "truncado": len(texto) > n})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


def _key_valida(v: str) -> bool:
    """Un placeholder («TU_CLAVE», «CAMBIAME»…) no es una credencial."""
    v = v.strip()
    if not v or v.startswith("TU_") or v.upper() in {"CAMBIAME", "PON_AQUI", "TODO", "XXX", "CHANGEME"}:
        return False
    return True


def _ddg_buscar(consulta: str, n: int) -> list[dict]:
    """Búsqueda web sin credencial vía DuckDuckGo Lite (HTML estático)."""
    r = _get("https://lite.duckduckgo.com/lite/", params={"q": consulta},
             headers={"Accept": "text/html"})
    links = re.findall(r"<a[^>]+href=['\"]([^'\"]*uddg=[^'\"]+)['\"][^>]*>(.*?)</a>", r.text, re.S | re.I)
    snips = [html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
             for s in re.findall(r"class=['\"]result-snippet['\"][^>]*>(.*?)</td>", r.text, re.S | re.I)]
    res: list[dict] = []
    for i, (href, titulo_html) in enumerate(links):
        m = re.search(r"uddg=([^&]+)", href)
        if not m:
            continue
        url = unquote(m.group(1))
        titulo = html.unescape(re.sub(r"<[^>]+>", "", titulo_html)).strip()
        if not titulo or not url.startswith("http"):
            continue
        res.append({"titulo": titulo, "url": url, "descripcion": snips[i] if i < len(snips) else ""})
        if len(res) >= n:
            break
    return res


@mcp.tool(name="inv_buscar_web")
@tenant_tool
def inv_buscar_web(consulta: str, max_resultados: int = 10, pais: str = "ES") -> str:
    """Búsqueda web (Brave Search si hay BRAVE_API_KEY válida; si no, DuckDuckGo sin credencial).
    Para localizar fuentes primarias y ver qué posiciona para una palabra clave."""
    n = max(1, min(int(max_resultados or 10), 20))
    key = os.getenv("BRAVE_API_KEY", "")
    if _key_valida(key):
        try:
            r = _get("https://api.search.brave.com/res/v1/web/search", params={"q": consulta, "count": n,
                                                                              "country": pais, "search_lang": "es"},
                     headers={"X-Subscription-Token": key.strip(), "Accept": "application/json"})
            res = [{"titulo": x.get("title"), "url": x.get("url"), "descripcion": re.sub(r"<[^>]+>", "", x.get("description") or "")}
                   for x in r.json().get("web", {}).get("results", [])]
            return _json({"ok": True, "motor": "brave", "consulta": consulta, "resultados": res})
        except Exception:
            pass  # clave inválida o cuota agotada → cae a DuckDuckGo
    try:
        res = _ddg_buscar(consulta, n)
        if not res:
            raise RuntimeError("DuckDuckGo no devolvió resultados")
        return _json({"ok": True, "motor": "duckduckgo", "consulta": consulta, "resultados": res})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="inv_especie")
@tenant_tool
def inv_especie(nombre: str, pais: str = "") -> str:
    """Verifica una especie marina: nombre científico aceptado y clasificación (WoRMS) y número de
    registros de presencia en GBIF (total y, si se indica, en el país ISO-2: EG, ES, MV, ID, MX…).
    Úsalo antes de afirmar que una especie se ve en un destino."""
    try:
        out: dict[str, Any] = {"ok": True, "consulta": nombre}
        try:
            w = _get(f"https://www.marinespecies.org/rest/AphiaRecordsByName/{quote(nombre)}", params={"like": "false", "marine_only": "true"})
            recs = w.json() if w.status_code == 200 and w.content else []
            if recs:
                r0 = recs[0]
                out["worms"] = {"aphia_id": r0.get("AphiaID"), "nombre_cientifico": r0.get("scientificname"), "autoria": r0.get("authority"),
                                "estado": r0.get("status"), "nombre_valido": r0.get("valid_name"), "familia": r0.get("family"),
                                "orden": r0.get("order"), "clase": r0.get("class"), "url": r0.get("url")}
        except Exception as exc:  # noqa: BLE001
            out["worms"] = {"error": str(exc)[:160]}
        m = _get("https://api.gbif.org/v1/species/match", params={"name": out.get("worms", {}).get("nombre_valido") or nombre}).json()
        out["gbif"] = {"clave": m.get("usageKey"), "nombre": m.get("scientificName"), "rango": m.get("rank"), "coincidencia": m.get("matchType")}
        if m.get("usageKey"):
            tot = _get("https://api.gbif.org/v1/occurrence/search", params={"taxonKey": m["usageKey"], "limit": 0}).json().get("count")
            out["gbif"]["registros_total"] = tot
            if pais:
                out["gbif"][f"registros_{pais.upper()}"] = _get("https://api.gbif.org/v1/occurrence/search",
                                                              params={"taxonKey": m["usageKey"], "country": pais.upper(), "limit": 0}).json().get("count")
        return _json(out)
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="inv_wikipedia")
@tenant_tool
def inv_wikipedia(titulo: str, idioma: str = "es") -> str:
    """Resumen de Wikipedia (contexto general; contrastar con fuentes primarias antes de publicar)."""
    try:
        r = _get(f"https://{idioma}.wikipedia.org/api/rest_v1/page/summary/{quote(titulo.replace(' ', '_'))}")
        d = r.json()
        return _json({"ok": True, "titulo": d.get("title"), "resumen": d.get("extract"), "url": (d.get("content_urls") or {}).get("desktop", {}).get("page")})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="inv_fecha")
@tenant_tool
def inv_fecha() -> str:
    """Fecha y hora actuales en Madrid (para planificar con fechas reales)."""
    from zoneinfo import ZoneInfo

    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    return _json({"ok": True, "ahora": ahora.isoformat(timespec="minutes"), "dia_semana": dias[ahora.weekday()]})


if __name__ == "__main__":
    mcp.run(transport="sse")
