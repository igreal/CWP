"""mcp-ic-registros · registros oficiales: BORME (actos inscritos y nuevos
entrantes), BOE (normativa del sector) y SEC EDGAR (competidores cotizados en EE. UU.).
No se guardan nombres de personas físicas: solo actos, cargos e importes.
"""
from __future__ import annotations

import io
import re
from datetime import date, datetime, timedelta

from pypdf import PdfReader

from icshared.ctx import tenant_tool
from icshared.http import client
from icshared.run import arrancar, servidor
from icshared.store import Grafo
from icshared.vig import (
    Barrido,
    asegurar_entidad,
    competidores,
    contiene,
    registrar,
    sector,
)

mcp = servidor("ic-registros", 8131, "Registros oficiales: BORME, BOE y SEC EDGAR.")

BOE = "https://www.boe.es/datosabiertos/api"
ACTOS = {
    "Fusión por absorción": "fusion_adquisicion", "Fusión": "fusion_adquisicion", "Escisión": "fusion_adquisicion",
    "Ampliación de capital": "ampliacion_capital", "Reducción de capital": "ampliacion_capital",
    "Declaración de concurso": "concurso_acreedores", "Situación concursal": "concurso_acreedores",
    "Disolución": "concurso_acreedores", "Extinción": "concurso_acreedores",
    "Nombramientos": "cambio_directivo", "Ceses/Dimisiones": "cambio_directivo", "Revocaciones": "cambio_directivo",
    "Cambio de domicilio social": "otro", "Cambio de objeto social": "cambio_mensaje",
    "Cambio de denominación social": "cambio_mensaje", "Transformación de sociedad": "otro",
    "Constitución": "otro", "Socio único": "fusion_adquisicion",
}
ENTRADA = re.compile(r"(?m)^(\d{5,7}) - (.+?)\.\s*$")
CARGOS = re.compile(r"(Adm\. Unico|Adm\. Solid\.|Adm\. Mancom\.|Consejero Delegado|Con\.Delegado|Presidente|Consejero|"
                    r"Secretario|Apoderado|Liquidador|Auditor)")
CAPITAL = re.compile(r"(?:Capital|Suscrito|Resultante Suscrito):\s*([\d.]+,\d{2})\s*Euros")


def _fecha(d: str | None) -> date:
    return datetime.strptime(d, "%Y-%m-%d").date() if d else date.today()


def _items(nodo, seccion=None):
    """Recorre el sumario JSON del BOE/BORME devolviendo items con su sección."""
    if isinstance(nodo, dict):
        sec = nodo["codigo"] if "nombre" in nodo and len(str(nodo.get("codigo", ""))) in (1, 2) else seccion
        if "titulo" in nodo and ("url_pdf" in nodo or "url_html" in nodo or "identificador" in nodo):
            u = nodo.get("url_html") or nodo.get("url_pdf")
            u = u.get("texto") if isinstance(u, dict) else u
            pdf = nodo.get("url_pdf")
            pdf = pdf.get("texto") if isinstance(pdf, dict) else pdf
            yield {"seccion": sec, "id": nodo.get("identificador"), "titulo": nodo["titulo"], "url": u, "pdf": pdf}
        for v in nodo.values():
            yield from _items(v, sec)
    elif isinstance(nodo, list):
        for v in nodo:
            yield from _items(v, seccion)


def sumario(diario: str, d: date) -> list[dict]:
    r = client().get(f"{BOE}/{diario}/sumario/{d:%Y%m%d}", headers={"Accept": "application/json"})
    return list(_items(r.json().get("data", {})))


def parse_borme_a(texto: str) -> list[dict]:
    """Entradas de la sección A: número, sociedad, actos, cargos (sin nombres), capital, objeto."""
    out = []
    marcas = list(ENTRADA.finditer(texto))
    for i, m in enumerate(marcas):
        cuerpo = texto[m.end(): marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)]
        actos = [a for a in ACTOS if re.search(rf"\b{re.escape(a)}\.", cuerpo)]
        objeto = re.search(r"Objeto social:\s*(.+?)\.\s*(?:Domicilio|Capital|Declaraci)", cuerpo, re.DOTALL)
        out.append({
            "numero": m.group(1), "sociedad": m.group(2).strip(), "actos": actos,
            "cargos": sorted(set(CARGOS.findall(cuerpo))),
            "capital": CAPITAL.findall(cuerpo)[:3],
            "objeto": re.sub(r"\s+", " ", objeto.group(1))[:400] if objeto else None,
        })
    return out


def borme_entradas(d: date, provincias: list[str] | None) -> list[dict]:
    out = []
    for it in sumario("borme", d):
        if it["seccion"] != "A" or not it.get("pdf"):
            continue
        if provincias and it["titulo"].strip().upper() not in {p.upper() for p in provincias}:
            continue
        pdf = PdfReader(io.BytesIO(client().get(it["pdf"]).content))
        texto = "\n".join(p.extract_text() or "" for p in pdf.pages)
        for e in parse_borme_a(texto):
            e.update({"provincia": it["titulo"], "url": it["pdf"], "boletin": it["id"]})
            out.append(e)
    return out


def _norm(s: str) -> str:
    s = re.sub(r"\b(S\.?A\.?U?|S\.?L\.?U?|SOCIEDAD (ANONIMA|LIMITADA)( UNIPERSONAL)?)\b\.?", "", s.upper())
    return re.sub(r"[^A-Z0-9Ñ]+", " ", s).strip()


@mcp.tool()
@tenant_tool
def borme_buscar(fecha: str | None = None, sociedades: list[str] | None = None,
                 provincias: list[str] | None = None, cwp_ctx: dict | None = None) -> dict:
    """Actos del BORME (sección A) de un día (AAAA-MM-DD), filtrados por sociedades y
    provincias. Devuelve actos, cargos e importes; nunca nombres de personas. [lectura]"""
    entradas = borme_entradas(_fecha(fecha), provincias)
    if sociedades:
        objetivo = {_norm(s) for s in sociedades}
        entradas = [e for e in entradas if _norm(e["sociedad"]) in objetivo]
    return {"fecha": str(_fecha(fecha)), "n": len(entradas), "entradas": entradas[:200]}


@mcp.tool()
@tenant_tool
def boe_buscar(fecha: str | None = None, palabras: list[str] | None = None, cwp_ctx: dict | None = None) -> dict:
    """Disposiciones del BOE de un día que contienen alguna palabra clave. [lectura]"""
    palabras = palabras or sector(cwp_ctx).get("boe_palabras", [])
    hits = [dict(it, coincide=contiene(it["titulo"], palabras)) for it in sumario("boe", _fecha(fecha))]
    return {"fecha": str(_fecha(fecha)), "items": [h for h in hits if h["coincide"]][:100]}


@mcp.tool()
@tenant_tool
def edgar_buscar(consulta: str, dias: int = 30, formularios: list[str] | None = None,
                 cwp_ctx: dict | None = None) -> dict:
    """Búsqueda de texto completo en SEC EDGAR (8-K, 10-K, 10-Q, S-1…) de los últimos días. [lectura]"""
    hasta, desde = date.today(), date.today() - timedelta(days=dias)
    params = {"q": consulta, "dateRange": "custom", "startdt": str(desde), "enddt": str(hasta)}
    if formularios:
        params["forms"] = ",".join(formularios)
    r = client().get("https://efts.sec.gov/LATEST/search-index", params=params)
    hits = []
    for h in r.json().get("hits", {}).get("hits", [])[:50]:
        s = h.get("_source", {})
        cik = (s.get("ciks") or [""])[0]
        hits.append({"empresa": (s.get("display_names") or [""])[0], "formulario": s.get("form"),
                     "fecha": s.get("file_date"), "adsh": s.get("adsh"),
                     "url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type={s.get('form')}"})
    return {"n": len(hits), "resultados": hits}


@mcp.tool()
@tenant_tool
def registros_barrido(fecha: str | None = None, cwp_ctx: dict | None = None) -> dict:
    """Barrido diario: actos BORME de los competidores, nuevos entrantes (constituciones
    cuyo objeto social contiene palabras del sector), normativa del BOE y EDGAR. [interna]"""
    d = _fecha(fecha)
    g, b, sec = Grafo(cwp_ctx), Barrido("registros"), sector(cwp_ctx)
    comps = competidores(cwp_ctx)
    mapa = {_norm(n): c for c in comps for n in [c["nombre"], *(c.get("alias") or []), (c.get("ids") or {}).get("razon_social") or ""] if n}
    try:
        for e in borme_entradas(d, sec.get("provincias_borme")):
            comp = mapa.get(_norm(e["sociedad"]))
            if comp:
                eid = asegurar_entidad(g, comp)
                for acto in e["actos"] or ["otro"]:
                    b.evento(registrar(g, cwp_ctx, capa="corporativo", tipo=ACTOS.get(acto, "otro"), entidad_id=eid,
                                       ts=f"{d}T00:00:00+00:00", url=e["url"], fuente=f"BORME {e['boletin']}",
                                       titulo=f"{comp['nombre']}: {acto}" + (f" (capital {e['capital'][0]} €)" if e["capital"] else ""),
                                       datos={k: e[k] for k in ("actos", "cargos", "capital", "provincia", "numero")},
                                       clave_dedupe=f"borme|{e['boletin']}|{e['numero']}|{acto}"))
            elif "Constitución" in e["actos"] and e["objeto"] and contiene(e["objeto"], sec.get("borme_objeto", [])):
                ent = g.entidad_alta("empresa", e["sociedad"], "entrante", sector=sec.get("nombre"))
                b.evento(registrar(g, cwp_ctx, capa="corporativo", tipo="producto_nuevo", entidad_id=ent["id"],
                                   ts=f"{d}T00:00:00+00:00", url=e["url"], fuente=f"BORME {e['boletin']}",
                                   titulo=f"Posible entrante: {e['sociedad']} ({e['provincia']})",
                                   resumen=f"Objeto social: {e['objeto']}", datos={"capital": e["capital"]},
                                   clave_dedupe=f"borme|{e['boletin']}|{e['numero']}|constitucion"))
    except Exception as ex:
        b.error("BORME", ex)
    try:
        palabras = sec.get("boe_palabras", [])
        for it in sumario("boe", d) if palabras else []:
            if contiene(it["titulo"], palabras):
                b.evento(registrar(g, cwp_ctx, capa="regulacion", tipo="norma", ts=f"{d}T00:00:00+00:00",
                                   url=it["url"], fuente=f"BOE {it['id']}", titulo=it["titulo"][:280],
                                   clave_dedupe=f"boe|{it['id']}"))
    except Exception as ex:
        b.error("BOE", ex)
    for comp in comps:
        q = (comp.get("ids") or {}).get("edgar")
        if not q:
            continue
        try:
            eid = asegurar_entidad(g, comp)
            for h in edgar_buscar(q, 2)["resultados"]:
                if h["formulario"] in ("8-K", "10-K", "10-Q", "S-1", "6-K", "20-F", "SC 13D"):
                    b.evento(registrar(g, cwp_ctx, capa="corporativo", tipo="otro", entidad_id=eid, url=h["url"],
                                       ts=f"{h['fecha']}T00:00:00+00:00", fuente="SEC EDGAR",
                                       titulo=f"{comp['nombre']}: presenta {h['formulario']}",
                                       clave_dedupe=f"edgar|{h['adsh']}"))
        except Exception as ex:
            b.error(f"EDGAR {comp['nombre']}", ex)
    return b.resultado()


if __name__ == "__main__":
    arrancar(mcp)
