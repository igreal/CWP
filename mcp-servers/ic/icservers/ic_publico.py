"""mcp-ic-publico · contratación y ayudas públicas: PLACSP (licitaciones y
adjudicaciones en España), TED (Unión Europea) y BDNS (subvenciones).
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta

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

mcp = servidor("ic-publico", 8132, "Licitaciones, adjudicaciones y subvenciones públicas (PLACSP, TED, BDNS).")

PLACSP = ("https://contrataciondelsectorpublico.gob.es/sindicacion/sindicacion_643/"
          "licitacionesPerfilesContratanteCompleto3.atom")
ATOM = "{http://www.w3.org/2005/Atom}"


def _local(el) -> str:
    return el.tag.rsplit("}", 1)[-1]


def _textos(el, nombre: str) -> list[str]:
    return [(x.text or "").strip() for x in el.iter() if _local(x) == nombre and x.text]


def parse_placsp(xml: bytes) -> tuple[list[dict], str | None]:
    root = ET.fromstring(xml)
    siguiente = None
    for l in root.findall(f"{ATOM}link"):
        if l.get("rel") == "next":
            siguiente = l.get("href")
    out = []
    for e in root.findall(f"{ATOM}entry"):
        link = e.find(f"{ATOM}link")
        out.append({
            "id": (e.findtext(f"{ATOM}id") or "").strip(),
            "titulo": (e.findtext(f"{ATOM}title") or "").strip(),
            "actualizado": (e.findtext(f"{ATOM}updated") or "")[:19],
            "url": link.get("href") if link is not None else None,
            "expediente": next(iter(_textos(e, "ContractFolderID")), None),
            "estado": next(iter(_textos(e, "ContractFolderStatusCode")), None),
            "organo": _organo(e),
            "cpv": sorted(set(_textos(e, "ItemClassificationCode"))),
            "importe": next(iter(_textos(e, "TotalAmount") or _textos(e, "TaxExclusiveAmount")), None),
            "adjudicatarios": _ganadores(e),
        })
    return out, siguiente


def _organo(e) -> str | None:
    for x in e.iter():
        if _local(x) == "LocatedContractingParty":
            return next(iter(_textos(x, "Name")), None)
    return None


def _ganadores(e) -> list[dict]:
    out = []
    for x in e.iter():
        if _local(x) == "WinningParty":
            nombre = next(iter(_textos(x, "Name")), None)
            nif = next(iter(_textos(x, "ID")), None)
            if nombre:
                out.append({"nombre": nombre, "nif": nif})
    return out


def placsp_leer(paginas: int = 3) -> list[dict]:
    url, out = PLACSP, []
    for _ in range(max(1, min(paginas, 20))):
        entradas, url = parse_placsp(client().get(url).content)
        out += entradas
        if not url:
            break
    return out


def _cpv_match(cpvs: list[str], prefijos: list[str]) -> bool:
    return any(c.startswith(str(p).rstrip("0") or str(p)) for c in cpvs for p in prefijos)


@mcp.tool()
@tenant_tool
def placsp_buscar(cpv: list[str] | None = None, palabras: list[str] | None = None,
                  paginas: int = 3, cwp_ctx: dict | None = None) -> dict:
    """Licitaciones y adjudicaciones recientes de PLACSP filtradas por CPV (prefijo) y
    palabras clave. Cada página son ~500 entradas recientes. [lectura]"""
    sec = sector(cwp_ctx)
    cpv, palabras = cpv or sec.get("cpv", []), palabras or sec.get("palabras_clave", [])
    res = [e for e in placsp_leer(paginas)
           if (cpv and _cpv_match(e["cpv"], cpv)) or (palabras and contiene(e["titulo"], palabras))]
    return {"n": len(res), "licitaciones": res[:150]}


@mcp.tool()
@tenant_tool
def ted_buscar(consulta: str | None = None, dias: int = 7, cpv: list[str] | None = None,
               paises: list[str] | None = None, cwp_ctx: dict | None = None) -> dict:
    """Anuncios de TED (UE) con la consulta experta de la API v3 o, si no se da, por CPV y
    países (ISO3, p. ej. ESP, PRT, FRA) de los últimos días. [lectura]"""
    sec = sector(cwp_ctx)
    if not consulta:
        desde = (date.today() - timedelta(days=dias)).strftime("%Y%m%d")
        partes = [f"publication-date>={desde}"]
        cpv = cpv or sec.get("cpv", [])
        if cpv:
            partes.append("classification-cpv IN (" + " ".join(cpv) + ")")
        paises = paises or sec.get("paises_ted", ["ESP"])
        partes.append("buyer-country IN (" + " ".join(paises) + ")")
        consulta = " AND ".join(partes)
    campos = sec.get("ted_campos", ["publication-number", "notice-title", "buyer-name", "publication-date",
                                    "classification-cpv", "notice-type", "winner-name"])
    r = client().post("https://api.ted.europa.eu/v3/notices/search",
                      json={"query": consulta, "fields": campos, "limit": 100, "page": 1})
    out = []
    for n in r.json().get("notices", []):
        num = n.get("publication-number")
        titulo = n.get("notice-title")
        if isinstance(titulo, dict):
            titulo = titulo.get("spa") or titulo.get("eng") or next(iter(titulo.values()), "")
        out.append({"numero": num, "titulo": titulo, "comprador": n.get("buyer-name"), "fecha": n.get("publication-date"),
                    "tipo": n.get("notice-type"), "ganador": n.get("winner-name"), "cpv": n.get("classification-cpv"),
                    "url": f"https://ted.europa.eu/es/notice/-/detail/{num}" if num else None})
    return {"consulta": consulta, "n": len(out), "anuncios": out}


@mcp.tool()
@tenant_tool
def bdns_buscar(texto: str, dias: int = 30, cwp_ctx: dict | None = None) -> dict:
    """Convocatorias de subvenciones de la BDNS que contienen el texto. [lectura]"""
    desde = (date.today() - timedelta(days=dias)).strftime("%d/%m/%Y")
    r = client().get("https://www.infosubvenciones.es/bdnstrans/api/convocatorias/busqueda",
                     params={"descripcion": texto, "fechaDesde": desde, "page": 0, "pageSize": 50,
                             "order": "fechaRecepcion", "direccion": "desc"})
    out = [{"id": c.get("numeroConvocatoria") or c.get("id"), "titulo": c.get("descripcion"),
            "organo": c.get("nivel2") or c.get("nivel1"), "fecha": c.get("fechaRecepcion"),
            "url": f"https://www.infosubvenciones.es/bdnstrans/GE/es/convocatorias/{c.get('numeroConvocatoria') or c.get('id')}"}
           for c in r.json().get("content", [])]
    return {"n": len(out), "convocatorias": out}


def _nif_norm(s: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


@mcp.tool()
@tenant_tool
def publico_barrido(paginas: int = 5, cwp_ctx: dict | None = None) -> dict:
    """Barrido diario: adjudicaciones a competidores (por NIF o nombre), licitaciones del
    sector (CPV/palabras), anuncios TED y subvenciones BDNS. [interna]"""
    g, b, sec = Grafo(cwp_ctx), Barrido("publico"), sector(cwp_ctx)
    comps = competidores(cwp_ctx)
    por_nif = {_nif_norm((c.get("ids") or {}).get("cif")): c for c in comps if (c.get("ids") or {}).get("cif")}
    por_nombre = {c["nombre"].upper(): c for c in comps}
    try:
        for e in placsp_leer(paginas):
            for w in e["adjudicatarios"]:
                comp = por_nif.get(_nif_norm(w.get("nif"))) or por_nombre.get((w.get("nombre") or "").upper())
                if comp:
                    b.evento(registrar(g, cwp_ctx, capa="publico", tipo="adjudicacion", entidad_id=asegurar_entidad(g, comp),
                                       url=e["url"], fuente="PLACSP", ts=f"{e['actualizado']}+00:00" if e["actualizado"] else None,
                                       titulo=f"{comp['nombre']} gana «{e['titulo'][:150]}»",
                                       datos={"importe": e["importe"], "organo": e["organo"], "cpv": e["cpv"], "expediente": e["expediente"]},
                                       clave_dedupe=f"placsp|adj|{e['id']}|{comp['nombre']}"))
            if (sec.get("cpv") and _cpv_match(e["cpv"], sec["cpv"])) or contiene(e["titulo"], sec.get("palabras_clave", [])):
                if e["estado"] in ("PUB", "EV", None):
                    b.evento(registrar(g, cwp_ctx, capa="publico", tipo="licitacion", url=e["url"], fuente="PLACSP",
                                       titulo=f"Licitación: {e['titulo'][:200]}", datos={"importe": e["importe"], "organo": e["organo"], "cpv": e["cpv"]},
                                       clave_dedupe=f"placsp|lic|{e['id']}"))
    except Exception as ex:
        b.error("PLACSP", ex)
    if sec.get("cpv"):
        try:
            for n in ted_buscar(None, 2, cwp_ctx=cwp_ctx)["anuncios"]:
                ganador = " ".join(n["ganador"]) if isinstance(n["ganador"], list) else (n["ganador"] or "")
                comp = next((c for c in comps if c["nombre"].upper() in ganador.upper()), None)
                b.evento(registrar(g, cwp_ctx, capa="publico", tipo="adjudicacion" if comp else "licitacion",
                                   entidad_id=asegurar_entidad(g, comp) if comp else None, url=n["url"], fuente="TED",
                                   titulo=(f"{comp['nombre']} gana: " if comp else "TED: ") + str(n["titulo"])[:200],
                                   clave_dedupe=f"ted|{n['numero']}"))
        except Exception as ex:
            b.error("TED", ex)
    for texto in sec.get("bdns_palabras", []):
        try:
            for c in bdns_buscar(texto, 2)["convocatorias"]:
                b.evento(registrar(g, cwp_ctx, capa="publico", tipo="subvencion", url=c["url"], fuente="BDNS",
                                   titulo=f"Subvención: {str(c['titulo'])[:200]}", clave_dedupe=f"bdns|{c['id']}"))
        except Exception as ex:
            b.error(f"BDNS {texto}", ex)
    return b.resultado()


if __name__ == "__main__":
    arrancar(mcp)
