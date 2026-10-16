#!/usr/bin/env python3
"""MCP Afiliados · programas de afiliación, catálogo de productos y destinos, enlaces con seguimiento
por pieza y canal, comprobación de enlaces e ingresos.

Datos en ``datos/subacuatico/afiliados/``:
  programas.yaml   programas (se crea con los de referencia la primera vez; completa los ids)
  afiliados.db     catálogo, enlaces generados, comprobaciones e ingresos (SQLite)
  informes/        CSV exportados de las redes (Amazon, Awin, Booking, GetYourGuide…) para importar

El subid de seguimiento es ``<pieza>-<canal>`` (sub-2026-0007-yt): así cada venta se atribuye a
una pieza y a un canal.

Gobierno recomendado en CWP:
  read   af_programas, af_productos, af_enlaces, af_informe, af_divulgacion, af_oportunidades
  write  af_alta_producto, af_generar_enlace, af_verificar_enlaces, af_importar_ingresos
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import sqlite3
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qsl, quote, urlencode, urlparse, urlunparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
import yaml
from mcp.server.fastmcp import FastMCP

from shared import subacuatico as S
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("Afiliados", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_AFILIADOS_PORT", "8125")))
_TRANSPORT: Optional[httpx.BaseTransport] = None

CANALES = {"blog": "web", "web": "web", "youtube": "yt", "yt": "yt", "short": "ys", "youtube_short": "ys",
           "instagram": "ig", "ig": "ig", "tiktok": "tt", "tt": "tt", "newsletter": "nl", "email": "nl"}

# Programas de referencia: equipo de buceo y viajes. Los ids van vacíos y el programa inactivo hasta
# que HUM-05 los rellena; comisiones y cookies son orientativas (⚠ verificar en cada red).
PROGRAMAS_REFERENCIA: dict[str, dict[str, Any]] = {
    "amazon_es": {
        "nombre": "Amazon Afiliados España", "red": "Amazon", "tipo": "equipo", "activo": False,
        "parametros": {"tag": ""}, "agregar_parametros": {"tag": "{tag}"},
        "etiquetas_por_canal": {"web": "", "yt": "", "ys": "", "ig": "", "tt": "", "nl": ""},
        "redireccion_propia": False, "dominios": ["amazon.es", "amzn.to", "amzn.eu"],
        "comision": "1-10 % según categoría (deportes ≈ 3-7 %) ⚠ verificar", "cookie": "24 h (90 días si se añade al carrito)",
        "divulgacion": "En calidad de Afiliado de Amazon, Subacuático obtiene ingresos por las compras adscritas que cumplen los requisitos aplicables.",
        "reglas": ["No mostrar precios ni valoraciones de Amazon copiados a mano (solo vía API y con fecha).",
                   "No usar enlaces de Amazon en correos ni PDF; no ocultar que el enlace lleva a Amazon (sin /ir/).",
                   "Un tracking ID distinto por canal (etiquetas_por_canal) para medir la atribución.",
                   "Incluir la frase de divulgación de Amazon en la página o descripción."]},
    "awin_tradeinn": {
        "nombre": "Tradeinn · Scubastore (Awin) ⚠ verificar red", "red": "Awin", "tipo": "equipo", "activo": False,
        "parametros": {"awinmid": "", "awinaffid": ""},
        "plantilla": "https://www.awin1.com/cread.php?awinmid={awinmid}&awinaffid={awinaffid}&clickref={subid}&ued={url_enc}",
        "redireccion_propia": True, "dominios": ["tradeinn.com", "scubastore.com"],
        "comision": "≈ 3-6 % ⚠ verificar", "cookie": "≈ 30 días ⚠ verificar",
        "divulgacion": "Este contenido incluye enlaces de afiliado: si compras a través de ellos, Subacuático recibe una comisión sin coste para ti.",
        "reglas": ["Enlazar a la ficha exacta del producto (talla/variante cuando aplique)."]},
    "awin_decathlon": {
        "nombre": "Decathlon España (Awin) ⚠ verificar", "red": "Awin", "tipo": "equipo", "activo": False,
        "parametros": {"awinmid": "", "awinaffid": ""},
        "plantilla": "https://www.awin1.com/cread.php?awinmid={awinmid}&awinaffid={awinaffid}&clickref={subid}&ued={url_enc}",
        "redireccion_propia": True, "dominios": ["decathlon.es"],
        "comision": "⚠ verificar", "cookie": "⚠ verificar",
        "divulgacion": "Este contenido incluye enlaces de afiliado: si compras a través de ellos, Subacuático recibe una comisión sin coste para ti.",
        "reglas": ["Gama de iniciación (Subea): ideal para guías de principiante y snorkel."]},
    "booking": {
        "nombre": "Booking.com Affiliate Partner Programme", "red": "Booking", "tipo": "viaje", "activo": False,
        "parametros": {"aid": ""}, "agregar_parametros": {"aid": "{aid}", "label": "{subid}"},
        "redireccion_propia": True, "dominios": ["booking.com"],
        "comision": "porcentaje de la comisión de Booking ⚠ verificar", "cookie": "sesión ⚠ verificar",
        "divulgacion": "Este contenido incluye enlaces de afiliado: si reservas a través de ellos, Subacuático recibe una comisión sin coste para ti.",
        "reglas": ["Enlazar a alojamientos cerca del centro de buceo o puerto de salida del destino."]},
    "getyourguide": {
        "nombre": "GetYourGuide Partner Program", "red": "GetYourGuide", "tipo": "viaje", "activo": False,
        "parametros": {"partner_id": ""}, "agregar_parametros": {"partner_id": "{partner_id}", "cmp": "{subid}"},
        "redireccion_propia": True, "dominios": ["getyourguide.es", "getyourguide.com"],
        "comision": "≈ 8 % ⚠ verificar", "cookie": "≈ 31 días ⚠ verificar",
        "divulgacion": "Este contenido incluye enlaces de afiliado: si reservas a través de ellos, Subacuático recibe una comisión sin coste para ti.",
        "reglas": ["Bautizos, snorkel y excursiones de buceo de operadores con valoraciones verificables."]},
    "civitatis": {
        "nombre": "Civitatis Afiliados", "red": "Civitatis", "tipo": "viaje", "activo": False,
        "parametros": {"aid": ""}, "agregar_parametros": {"aid": "{aid}", "cmp": "{subid}"},
        "redireccion_propia": True, "dominios": ["civitatis.com"],
        "comision": "≈ 8 % ⚠ verificar", "cookie": "⚠ verificar",
        "divulgacion": "Este contenido incluye enlaces de afiliado: si reservas a través de ellos, Subacuático recibe una comisión sin coste para ti.",
        "reglas": ["Actividades en español: fuerte en mercado España y LATAM."]},
    "liveaboard": {
        "nombre": "LiveAboard.com Partners (cruceros de buceo)", "red": "LiveAboard", "tipo": "viaje", "activo": False,
        "parametros": {"aid": ""}, "agregar_parametros": {"aid": "{aid}", "subid": "{subid}"},
        "redireccion_propia": True, "dominios": ["liveaboard.com"],
        "comision": "⚠ verificar en el panel de partners", "cookie": "⚠ verificar",
        "divulgacion": "Este contenido incluye enlaces de afiliado: si reservas a través de ellos, Subacuático recibe una comisión sin coste para ti.",
        "reglas": ["Ticket alto: guías de destino (Mar Rojo, Maldivas, Raja Ampat, Galápagos) y temporadas.",
                   "Nunca afirmar disponibilidad o precio: enlazar a la búsqueda del destino."]},
    "seguro_buceo": {
        "nombre": "Seguro de viaje y buceo (programa a elegir) ⚠ verificar", "red": "Directa", "tipo": "viaje", "activo": False,
        "parametros": {}, "agregar_parametros": {"ref": "{subid}"},
        "redireccion_propia": True, "dominios": [],
        "comision": "⚠ verificar", "cookie": "⚠ verificar",
        "divulgacion": "Este contenido incluye enlaces de afiliado: si contratas a través de ellos, Subacuático recibe una comisión sin coste para ti.",
        "reglas": ["Nunca dar consejo sobre coberturas concretas: remitir a las condiciones de la póliza.",
                   "Verificar que la póliza cubre buceo con escafandra a la profundidad que trate la pieza."]},
}


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _dir() -> Path:
    d = S.base_dir() / "afiliados"
    (d / "informes").mkdir(parents=True, exist_ok=True)
    return d


def programas() -> dict[str, dict[str, Any]]:
    p = _dir() / "programas.yaml"
    if not p.exists():
        cab = ("# Programas de afiliación de Subacuático. Rellena los ids (parametros) y pon activo: true.\n"
               "# Comisiones y cookies orientativas: compruébalas en el panel de cada red.\n")
        p.write_text(cab + yaml.safe_dump(PROGRAMAS_REFERENCIA, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def _db() -> sqlite3.Connection:
    c = sqlite3.connect(_dir() / "afiliados.db", timeout=30)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS productos (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, categoria TEXT, programa TEXT NOT NULL,
        url TEXT NOT NULL, marca TEXT, nivel TEXT, precio_ref TEXT, notas TEXT, estado TEXT DEFAULT 'activo',
        http_estado INTEGER, comprobado TEXT, creado TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(programa, url));
    CREATE TABLE IF NOT EXISTS enlaces (slug TEXT PRIMARY KEY, programa TEXT NOT NULL, producto_id INTEGER, url_destino TEXT NOT NULL,
        url_afiliado TEXT NOT NULL, pieza TEXT, canal TEXT, subid TEXT, url_corta TEXT, estado TEXT DEFAULT 'activo',
        http_estado INTEGER, comprobado TEXT, creado TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS ingresos (id INTEGER PRIMARY KEY, fecha TEXT, programa TEXT, subid TEXT, pieza TEXT, canal TEXT,
        pedidos REAL, ventas REAL, comision REAL, moneda TEXT, estado TEXT, fuente TEXT, UNIQUE(fecha, programa, subid, fuente, comision));
    """)
    return c


def _slug(texto: str) -> str:
    t = unicodedata.normalize("NFD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "enlace"


def subid(pieza: str, canal: str) -> str:
    c = CANALES.get((canal or "web").lower())
    if c is None:
        raise ValueError(f"Canal desconocido «{canal}»: usa blog, youtube, short, instagram, tiktok o newsletter.")
    return f"{S.validar_pieza(pieza).lower()}-{c}" if pieza else f"general-{c}"


def construir_url(prog: dict[str, Any], url: str, sid: str, canal_corto: str = "web") -> str:
    """URL de afiliado a partir de la plantilla o de los parámetros a añadir."""
    params = dict(prog.get("parametros") or {})
    por_canal = (prog.get("etiquetas_por_canal") or {}).get(canal_corto)
    if por_canal and "tag" in params:
        params["tag"] = por_canal
    faltan = [k for k, v in params.items() if not v]
    if faltan:
        raise ValueError(f"El programa «{prog.get('nombre')}» no tiene configurados {faltan} (programas.yaml).")
    dominios = prog.get("dominios") or []
    host = (urlparse(url).hostname or "").lower()
    if dominios and not any(host == d or host.endswith("." + d) for d in dominios):
        raise ValueError(f"La URL {host} no pertenece al programa ({', '.join(dominios)}).")
    valores = {**params, "subid": sid, "url": url, "url_enc": quote(url, safe="")}
    if prog.get("plantilla"):
        return prog["plantilla"].format(**valores)
    u = urlparse(url)
    q = dict(parse_qsl(u.query))
    q.update({k: str(v).format(**valores) for k, v in (prog.get("agregar_parametros") or {}).items()})
    return urlunparse(u._replace(query=urlencode(q)))


def _programa(pid: str) -> dict[str, Any]:
    ps = programas()
    if pid not in ps:
        raise ValueError(f"Programa desconocido «{pid}». Disponibles: {', '.join(ps)}")
    p = ps[pid]
    if not p.get("activo"):
        raise ValueError(f"El programa «{pid}» no está activo: HUM-05 debe darse de alta, rellenar sus ids y poner activo: true.")
    return p


@mcp.tool(name="af_programas")
@tenant_tool
def af_programas(tipo: str = "") -> str:
    """Programas de afiliación: activos o no, red, comisión y cookie orientativas, reglas y divulgación.
    tipo: equipo o viaje."""
    try:
        out = []
        for pid, p in programas().items():
            if tipo and p.get("tipo") != tipo:
                continue
            out.append({"id": pid, **{k: p.get(k) for k in ("nombre", "red", "tipo", "activo", "comision", "cookie",
                                                            "redireccion_propia", "dominios", "reglas", "divulgacion")},
                        "configurado": all(v for v in (p.get("parametros") or {}).values())})
        return _json({"ok": True, "programas": out})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="af_productos")
@tenant_tool
def af_productos(busqueda: str = "", categoria: str = "", programa: str = "", nivel: str = "", max_resultados: int = 50) -> str:
    """Catálogo de productos y destinos afiliables (lo mantiene DW-08). categoria: p. ej. ordenadores,
    mascaras, aletas, reguladores, trajes, linternas, camaras, viajes-mar-rojo… nivel: iniciacion, intermedio, avanzado."""
    try:
        q, a = "SELECT * FROM productos WHERE estado!='retirado'", []
        for col, v in (("categoria", categoria), ("programa", programa), ("nivel", nivel)):
            if v:
                q += f" AND {col}=?"
                a.append(v)
        if busqueda:
            q += " AND (nombre LIKE ? OR marca LIKE ? OR notas LIKE ?)"
            a += [f"%{busqueda}%"] * 3
        q += " ORDER BY categoria, nombre LIMIT ?"
        a.append(max(1, min(int(max_resultados or 50), 300)))
        with _db() as c:
            return _json({"ok": True, "productos": [dict(r) for r in c.execute(q, a).fetchall()]})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="af_alta_producto")
@tenant_tool
def af_alta_producto(nombre: str, programa: str, url: str, categoria: str, marca: str = "", nivel: str = "",
                     precio_referencia: str = "", notas: str = "") -> str:
    """Añade (o actualiza) un producto o destino al catálogo. url: ficha del comercio SIN parámetros de
    afiliado. precio_referencia es orientativo e interno (no se publica). notas: por qué lo recomendamos,
    para quién, fuentes de las especificaciones."""
    try:
        prog = programas().get(programa)
        if prog is None:
            raise ValueError(f"Programa desconocido «{programa}»")
        host = (urlparse(url).hostname or "").lower()
        if prog.get("dominios") and not any(host == d or host.endswith("." + d) for d in prog["dominios"]):
            raise ValueError(f"{host} no pertenece al programa {programa}")
        with _db() as c:
            c.execute("""INSERT INTO productos (nombre, categoria, programa, url, marca, nivel, precio_ref, notas)
                         VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(programa, url) DO UPDATE SET nombre=excluded.nombre,
                         categoria=excluded.categoria, marca=excluded.marca, nivel=excluded.nivel,
                         precio_ref=excluded.precio_ref, notas=excluded.notas, estado='activo'""",
                      (nombre, categoria, programa, url, marca, nivel, precio_referencia, notas))
            pid = c.execute("SELECT id FROM productos WHERE programa=? AND url=?", (programa, url)).fetchone()[0]
        return _json({"ok": True, "id": pid})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="af_generar_enlace")
@tenant_tool
def af_generar_enlace(programa: str, pieza: str, canal: str, url: str = "", producto_id: int = 0, nombre_corto: str = "") -> str:
    """Enlace de afiliado con seguimiento <pieza>-<canal>. Da url_afiliado y, si el programa admite
    redirección propia, la ruta /ir/<slug> que hay que crear en WordPress (wp_crear_redireccion) y usar
    en el texto con rel="sponsored noopener". Amazon: se usa el enlace directo (sin /ir/)."""
    try:
        prog = _programa(programa)
        if producto_id and not url:
            with _db() as c:
                r = c.execute("SELECT url, nombre FROM productos WHERE id=?", (int(producto_id),)).fetchone()
            if r is None:
                raise ValueError(f"No existe el producto {producto_id}")
            url, nombre_corto = r["url"], nombre_corto or r["nombre"]
        if not url:
            raise ValueError("Falta url o producto_id.")
        sid = subid(pieza, canal)
        canal_corto = sid.rsplit("-", 1)[-1]
        url_af = construir_url(prog, url, sid, canal_corto)
        base_slug = _slug(nombre_corto or urlparse(url).path.rsplit("/", 1)[-1])
        slug = f"{base_slug}-{canal_corto}"
        with _db() as c:
            n = 1
            while c.execute("SELECT 1 FROM enlaces WHERE slug=? AND url_afiliado!=?", (slug, url_af)).fetchone():
                n += 1
                slug = f"{base_slug}-{canal_corto}{n}"
            ruta = f"/ir/{slug}" if prog.get("redireccion_propia") else None
            c.execute("""INSERT OR REPLACE INTO enlaces (slug, programa, producto_id, url_destino, url_afiliado, pieza, canal, subid, url_corta)
                         VALUES (?,?,?,?,?,?,?,?,?)""", (slug, programa, producto_id or None, url, url_af,
                                                          S.validar_pieza(pieza) if pieza else None, canal_corto, sid, ruta))
        if pieza:
            S.actualizar_metadatos(pieza, {"afiliacion": True, "enlaces_afiliado": {slug: {"programa": programa, "canal": canal_corto,
                                                                                            "url": ruta or url_af}}})
        return _json({"ok": True, "slug": slug, "subid": sid, "url_afiliado": url_af, "ruta_redireccion": ruta,
                      "usar_en_texto": ruta or url_af, "atributos_html": 'rel="sponsored noopener" target="_blank"',
                      "divulgacion": prog.get("divulgacion"),
                      "siguiente": f"wp_crear_redireccion(origen='{ruta}', destino=url_afiliado)" if ruta else None})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="af_enlaces")
@tenant_tool
def af_enlaces(pieza: str = "", programa: str = "", estado: str = "") -> str:
    """Enlaces generados (por pieza, programa o estado: activo, roto, revisar)."""
    try:
        q, a = "SELECT * FROM enlaces WHERE 1=1", []
        if pieza:
            q += " AND pieza=?"
            a.append(S.validar_pieza(pieza))
        if programa:
            q += " AND programa=?"
            a.append(programa)
        if estado:
            q += " AND estado=?"
            a.append(estado)
        with _db() as c:
            return _json({"ok": True, "enlaces": [dict(r) for r in c.execute(q + " ORDER BY creado DESC LIMIT 300", a).fetchall()]})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


AGOTADO_RE = re.compile(r"(agotado|no disponible|sin stock|out of stock|currently unavailable|producto descatalogado)", re.I)


def comprobar_url(url: str) -> tuple[str, Optional[int]]:
    try:
        with httpx.Client(timeout=20, follow_redirects=True, transport=_TRANSPORT,
                          headers={"User-Agent": "Mozilla/5.0 (compatible; SubacuaticoLinkCheck/1.0)", "Accept-Language": "es-ES"}) as h:
            r = h.get(url)
        host = (urlparse(str(r.url)).hostname or "")
        if r.status_code in (403, 429, 503) and ("amazon" in host or "booking" in host):
            return "no_verificable", r.status_code
        if r.status_code >= 400:
            return "roto", r.status_code
        if AGOTADO_RE.search(r.text[:300000]):
            return "revisar", r.status_code
        return "activo", r.status_code
    except httpx.HTTPError:
        return "roto", None


@mcp.tool(name="af_verificar_enlaces")
@tenant_tool
def af_verificar_enlaces(pieza: str = "", max_enlaces: int = 40) -> str:
    """Comprueba que los productos y enlaces responden (404, agotado/no disponible). Marca roto o revisar
    y devuelve la lista de problemas con las piezas afectadas."""
    try:
        hoy = date.today().isoformat()
        problemas = []
        with _db() as c:
            q, a = "SELECT * FROM enlaces WHERE estado!='retirado'", []
            if pieza:
                q += " AND pieza=?"
                a.append(S.validar_pieza(pieza))
            q += " ORDER BY COALESCE(comprobado,'') LIMIT ?"
            a.append(max(1, min(int(max_enlaces or 40), 200)))
            filas = [dict(r) for r in c.execute(q, a).fetchall()]
        vistos: dict[str, tuple[str, Optional[int]]] = {}
        for f in filas:
            res = vistos.get(f["url_destino"]) or comprobar_url(f["url_destino"])
            vistos[f["url_destino"]] = res
            with _db() as c:
                c.execute("UPDATE enlaces SET estado=?, http_estado=?, comprobado=? WHERE slug=?", (res[0], res[1], hoy, f["slug"]))
                if f.get("producto_id"):
                    c.execute("UPDATE productos SET http_estado=?, comprobado=? WHERE id=?", (res[1], hoy, f["producto_id"]))
            if res[0] in ("roto", "revisar"):
                problemas.append({"slug": f["slug"], "pieza": f["pieza"], "programa": f["programa"], "estado": res[0],
                                  "http": res[1], "url": f["url_destino"]})
        return _json({"ok": True, "comprobados": len(filas), "problemas": problemas})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


_COLS = {
    "fecha": ("fecha", "date", "transaction date", "booking date", "día", "dia", "click date", "transaction_date"),
    "subid": ("subid", "sub id", "clickref", "click ref", "label", "cmp", "tracking id", "campaign", "etiqueta", "sub_id", "ref"),
    "pedidos": ("pedidos", "orders", "items shipped", "bookings", "reservas", "conversions", "artículos enviados", "articulos enviados"),
    "ventas": ("ventas", "sale amount", "revenue", "ingresos por envíos", "ingresos por envios", "booking value", "importe"),
    "comision": ("comision", "comisión", "commission", "earnings", "ganancias", "commission amount", "comisiones"),
    "moneda": ("moneda", "currency", "divisa"),
    "estado": ("estado", "status", "commission status"),
}


def _num(v: Any) -> float:
    s = str(v or "").strip().replace("€", "").replace("$", "").replace(" ", "")
    if re.match(r"^-?\d{1,3}(\.\d{3})*(,\d+)?$", s):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".") if s.count(",") == 1 and "." not in s else s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def leer_informe(texto: str) -> list[dict[str, Any]]:
    """CSV de una red → filas normalizadas (fecha, subid, pedidos, ventas, comision, moneda, estado)."""
    muestra = texto[:4000]
    sep = max(";,\t", key=muestra.count) if muestra else ","
    lector = csv.reader(io.StringIO(texto), delimiter=sep)
    filas = [f for f in lector if any(x.strip() for x in f)]
    # cabecera = primera fila que contiene una columna de comisión
    idx = next((i for i, f in enumerate(filas[:15]) if any(c.strip().lower() in _COLS["comision"] for c in f)), 0)
    cab = [c.strip().lower() for c in filas[idx]]
    mapa = {k: next((cab.index(n) for n in nombres if n in cab), None) for k, nombres in _COLS.items()}
    if mapa["comision"] is None:
        raise ValueError(f"No encuentro la columna de comisión en el CSV. Cabecera: {filas[idx] if filas else []}")
    out = []
    for f in filas[idx + 1:]:
        g = lambda k: f[mapa[k]] if mapa[k] is not None and mapa[k] < len(f) else ""  # noqa: E731
        sid = g("subid").strip().lower()
        m = re.match(r"^(sub-\d{4}-\d{4})-(web|yt|ys|ig|tt|nl)$", sid)
        out.append({"fecha": g("fecha").strip()[:10], "subid": sid, "pieza": m.group(1).upper() if m else None,
                    "canal": m.group(2) if m else None, "pedidos": _num(g("pedidos")), "ventas": _num(g("ventas")),
                    "comision": _num(g("comision")), "moneda": g("moneda") or "EUR", "estado": g("estado")})
    return out


@mcp.tool(name="af_importar_ingresos")
@tenant_tool
def af_importar_ingresos(fichero: str, programa: str) -> str:
    """Importa un informe CSV exportado de la red (déjalo en datos/subacuatico/afiliados/informes/) y
    atribuye cada comisión a pieza y canal por el subid. Idempotente."""
    try:
        if "/" in fichero or ".." in fichero:
            raise ValueError("Indica solo el nombre del fichero de la carpeta informes/.")
        if programa not in programas():
            raise ValueError(f"Programa desconocido «{programa}»")
        p = _dir() / "informes" / fichero
        if not p.exists():
            disp = ", ".join(sorted(x.name for x in (_dir() / "informes").iterdir())) or "ninguno"
            raise FileNotFoundError(f"No existe {fichero}. Informes disponibles: {disp}")
        texto = p.read_bytes().decode("utf-8-sig", errors="replace")
        filas = leer_informe(texto)
        n = 0
        with _db() as c:
            for f in filas:
                cur = c.execute("""INSERT OR IGNORE INTO ingresos (fecha, programa, subid, pieza, canal, pedidos, ventas, comision, moneda, estado, fuente)
                                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""", (f["fecha"], programa, f["subid"], f["pieza"], f["canal"], f["pedidos"],
                                                                      f["ventas"], f["comision"], f["moneda"], f["estado"], fichero))
                n += cur.rowcount
        sin = sum(1 for f in filas if not f["pieza"])
        return _json({"ok": True, "filas": len(filas), "importadas": n, "sin_atribuir": sin,
                      "comision_total": round(sum(f["comision"] for f in filas), 2)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="af_informe")
@tenant_tool
def af_informe(desde: str = "", hasta: str = "", agrupar_por: str = "pieza") -> str:
    """Ingresos de afiliación agrupados por pieza, canal, programa o mes. Fechas AAAA-MM-DD (por defecto
    los últimos 90 días)."""
    try:
        col = {"pieza": "pieza", "canal": "canal", "programa": "programa", "mes": "substr(fecha,1,7)"}.get(agrupar_por)
        if not col:
            raise ValueError("agrupar_por: pieza, canal, programa o mes")
        d = desde or (date.today() - timedelta(days=90)).isoformat()
        h = hasta or date.today().isoformat()
        with _db() as c:
            filas = c.execute(f"""SELECT {col} AS grupo, COUNT(*) AS lineas, SUM(pedidos) AS pedidos, ROUND(SUM(ventas),2) AS ventas,
                                  ROUND(SUM(comision),2) AS comision FROM ingresos WHERE fecha BETWEEN ? AND ?
                                  GROUP BY grupo ORDER BY comision DESC""", (d, h)).fetchall()
            enl = c.execute("SELECT COUNT(*) FROM enlaces").fetchone()[0]
        return _json({"ok": True, "desde": d, "hasta": h, "agrupado_por": agrupar_por, "enlaces_generados": enl,
                      "filas": [dict(r) for r in filas], "total_comision": round(sum((r["comision"] or 0) for r in filas), 2)})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


TEXTOS_CANAL = {
    "web": "Aviso: este artículo contiene enlaces de afiliado. Si compras o reservas a través de ellos, Subacuático recibe una pequeña comisión sin coste adicional para ti. Solo recomendamos lo que elegiríamos nosotros; ninguna marca ha revisado este contenido antes de publicarse.",
    "yt": "Enlaces de afiliado: si compras o reservas a través de ellos, Subacuático recibe una comisión sin coste para ti.",
    "ys": "Enlaces de afiliado en la descripción. #afiliados",
    "ig": "Contiene enlaces de afiliado (link en la bio). #afiliados",
    "tt": "Enlaces de afiliado en el perfil. #afiliados",
    "nl": "Este correo contiene enlaces de afiliado: si compras a través de ellos, Subacuático recibe una comisión sin coste para ti.",
}


@mcp.tool(name="af_divulgacion")
@tenant_tool
def af_divulgacion(canal: str, programas_usados: str = "", patrocinio_marca: str = "", contenido_ia: bool = False) -> str:
    """Textos de divulgación obligatorios para un canal: afiliación, frases exigidas por cada programa
    (p. ej. Amazon), patrocinio («Publicidad · colaboración pagada con <marca>») y contenido generado con IA."""
    try:
        cc = CANALES.get((canal or "").lower())
        if cc is None:
            raise ValueError("canal: blog, youtube, short, instagram, tiktok o newsletter")
        ps = programas()
        textos = []
        usados = [x.strip() for x in programas_usados.split(",") if x.strip()]
        if usados:
            textos.append(TEXTOS_CANAL[cc])
            for u in usados:
                frase = (ps.get(u) or {}).get("divulgacion")
                if u.startswith("amazon") and frase:
                    textos.append(frase)
        if patrocinio_marca:
            textos.insert(0, f"Publicidad · Colaboración pagada con {patrocinio_marca}." if cc != "web"
                          else f"Contenido patrocinado por {patrocinio_marca}. {patrocinio_marca} no ha decidido el contenido editorial.")
        if contenido_ia:
            textos.append("Imágenes generadas con IA con fines ilustrativos." if cc in ("web", "ig") else "Contenido generado con IA (imágenes y voz).")
        ubicacion = {"web": "al principio del artículo, antes del primer enlace", "yt": "primeras líneas de la descripción (antes de «mostrar más») y en voz o rótulo al mencionar el producto",
                     "ys": "descripción y rótulo en pantalla", "ig": "primera línea del pie de foto (no solo en hashtags al final)",
                     "tt": "en el texto y activando contenido de marca si hay patrocinio", "nl": "cabecera del correo"}[cc]
        return _json({"ok": True, "canal": cc, "textos": textos, "ubicacion": ubicacion})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


@mcp.tool(name="af_oportunidades")
@tenant_tool
def af_oportunidades() -> str:
    """Pistas comerciales para el Director Creativo: categorías y programas con más comisión, productos
    del catálogo sin pieza que los enlace y enlaces rotos que restan ingresos."""
    try:
        with _db() as c:
            top = [dict(r) for r in c.execute("""SELECT programa, ROUND(SUM(comision),2) AS comision, SUM(pedidos) AS pedidos FROM ingresos
                                                  WHERE fecha >= ? GROUP BY programa ORDER BY comision DESC""",
                                               ((date.today() - timedelta(days=180)).isoformat(),)).fetchall()]
            sin_pieza = [dict(r) for r in c.execute("""SELECT p.id, p.nombre, p.categoria, p.programa FROM productos p
                                                       WHERE p.estado='activo' AND NOT EXISTS (SELECT 1 FROM enlaces e WHERE e.producto_id=p.id)
                                                       LIMIT 30""").fetchall()]
            rotos = [dict(r) for r in c.execute("SELECT slug, pieza, programa, estado FROM enlaces WHERE estado IN ('roto','revisar')").fetchall()]
            cats = [dict(r) for r in c.execute("""SELECT categoria, COUNT(*) AS productos FROM productos WHERE estado='activo'
                                                   GROUP BY categoria ORDER BY productos DESC""").fetchall()]
        return _json({"ok": True, "programas_que_mas_comisionan": top, "productos_sin_pieza": sin_pieza,
                      "enlaces_con_problemas": rotos, "catalogo_por_categoria": cats,
                      "programas_inactivos": [k for k, v in programas().items() if not v.get("activo")]})
    except Exception as exc:  # noqa: BLE001
        return _json(S.error_payload(exc))


if __name__ == "__main__":
    mcp.run(transport="sse")
