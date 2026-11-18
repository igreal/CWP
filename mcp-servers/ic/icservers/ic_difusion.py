"""mcp-ic-difusion · boletines de inteligencia por email a listas de distribución.

Flujo: ``boletin_preparar`` (interna) → ``boletin_verificar`` (interna, determinista)
→ aprobación humana en CWP → ``boletin_enviar`` (externa). Los destinatarios
nunca los decide el modelo: salen de la lista configurada por personas
(``listas.yaml`` o una hoja de Google), menos las bajas.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path
from typing import Any, Literal

import httpx
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pydantic import BaseModel, Field, ValidationError, field_validator

from icshared import config
from icshared.ctx import google_token, tenant_dir, tenant_slug, tenant_tool
from icshared.run import arrancar, servidor
from icshared.store import Grafo, ahora, expresion

mcp = servidor("ic-difusion", 8139, "Prepara, verifica y envía los boletines de inteligencia a "
               "las listas de distribución configuradas. El envío requiere un boletín verificado "
               "y aprobación humana.")

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
_env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))

TIPOS = {"semanal": "Boletín semanal", "flash": "Alerta", "deep_dive": "Informe trimestral",
         "dd": "Due diligence comercial", "diario": "Boletín diario"}

# --- contrato del boletín ------------------------------------------------------


class Item(BaseModel):
    titular: str = Field(min_length=8, max_length=160)
    lectura: str = Field(min_length=20, max_length=1200)
    implicacion: str = Field(min_length=10, max_length=600)
    accion: str | None = Field(default=None, max_length=400)
    probabilidad: float | None = Field(default=None, ge=0, le=1)
    prioridad: Literal["alta", "media", "baja"] = "media"
    entidades: list[str] = []
    evidencias: list[str] = Field(min_length=1)


class Seccion(BaseModel):
    titulo: str = Field(min_length=3, max_length=80)
    items: list[Item] = Field(min_length=1, max_length=8)


class Boletin(BaseModel):
    titulo: str = Field(min_length=5, max_length=120)
    desde: str
    hasta: str
    resumen: list[str] = Field(min_length=1, max_length=5)
    secciones: list[Seccion] = Field(min_length=1, max_length=8)
    predicciones: list[str] = []
    incluir_track_record: bool = True
    firma: str = Field(min_length=3, max_length=80)

    @field_validator("resumen")
    @classmethod
    def _res(cls, v: list[str]) -> list[str]:
        for r in v:
            if len(r) > 280:
                raise ValueError("cada punto del resumen debe tener como máximo 280 caracteres")
        return v


# --- comprobaciones deterministas -----------------------------------------------

PII = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "dirección de email"),
    (re.compile(r"(?<![\d.,])(?:\+34\s?)?[6789]\d{2}[\s-]?\d{3}[\s-]?\d{3}(?![\d,]|\.\d)(?!\s?(?:€|EUR|euros|M€|k€))"), "teléfono"),
    (re.compile(r"\b\d{8}[A-HJ-NP-TV-Z]\b"), "DNI"),
    (re.compile(r"\b[XYZ]\d{7}[A-Z]\b"), "NIE"),
    (re.compile(r"\bES\d{2}(?:\s?\d{4}){5}\b"), "IBAN"),
]
ABSOLUTOS = re.compile(r"\b(sin duda|seguro que|definitivamente|con total certeza|es indudable|garantizad[oa])\b", re.IGNORECASE)
INVERSION = re.compile(r"\b(compr(ar|e)n? acciones|vend(er|an) acciones|recomendamos invertir|precio objetivo|sobreponderar|infraponderar)\b", re.IGNORECASE)


def _textos(b: Boletin) -> list[str]:
    out = [b.titulo, *b.resumen]
    for s in b.secciones:
        for it in s.items:
            out += [it.titular, it.lectura, it.implicacion, it.accion or ""]
    return out


def verificar(b: Boletin, g: Grafo, lista: str, cwp_ctx) -> dict[str, Any]:
    errores, avisos = [], []
    for s in b.secciones:
        for it in s.items:
            for e in it.evidencias:
                ev = g.evento(e)
                if not ev:
                    errores.append(f"«{it.titular}»: la evidencia {e} no existe en el grafo")
                elif not ev.get("url") and ev.get("capa") != "interno":
                    avisos.append(f"«{it.titular}»: la evidencia {e} no tiene URL verificable")
                elif ev["ts"][:10] < b.desde[:10]:
                    avisos.append(f"«{it.titular}»: la evidencia {e} es anterior al periodo")
            for ent in it.entidades:
                if not g.entidad(ent):
                    errores.append(f"«{it.titular}»: la entidad {ent} no existe")
            if it.probabilidad is None and re.search(r"\b(probable|previsible|podría|apunta a)\b", it.lectura, re.IGNORECASE):
                avisos.append(f"«{it.titular}»: lenguaje estimativo sin probabilidad explícita")
    for pid in b.predicciones:
        p = g.prediccion(pid)
        if not p:
            errores.append(f"la predicción {pid} no existe")
        elif p["estado"] != "abierta":
            avisos.append(f"la predicción {pid} ya está resuelta")
    for t in _textos(b):
        for rx, nombre in PII:
            if rx.search(t):
                errores.append(f"datos personales ({nombre}) en el texto: «{t[:60]}…»")
        if ABSOLUTOS.search(t):
            errores.append(f"certeza absoluta no permitida: «{ABSOLUTOS.search(t).group(0)}»")
        if INVERSION.search(t):
            errores.append(f"posible recomendación de inversión: «{INVERSION.search(t).group(0)}»")
    lst = _lista(cwp_ctx, lista)
    if not lst:
        errores.append(f"la lista «{lista}» no existe")
    elif not _destinatarios(cwp_ctx, lista):
        errores.append(f"la lista «{lista}» no tiene destinatarios activos")
    return {"ok": not errores, "errores": errores, "avisos": avisos, "verificado_en": ahora()}


# --- listas -----------------------------------------------------------------------


def _sal(cwp_ctx) -> bytes:
    base = os.getenv("CWP_SECRETS_KEY") or os.getenv("IC_LIST_SALT") or "argos-ic"
    return hashlib.sha256(f"{base}|{tenant_slug(cwp_ctx)}".encode()).digest()


def email_hash(cwp_ctx, email: str) -> str:
    return hmac.new(_sal(cwp_ctx), email.strip().lower().encode(), hashlib.sha256).hexdigest()


def _lista(cwp_ctx, lista: str) -> dict | None:
    return (config.listas(cwp_ctx).get("listas") or {}).get(lista)


def _de_hoja(cwp_ctx, fuente: dict) -> list[dict]:
    token = google_token(cwp_ctx) or config.secreto("IC_GOOGLE_TOKEN")
    if not token:
        raise RuntimeError("la lista se lee de una hoja de Google y la empresa no tiene Google conectado")
    rango = fuente.get("rango", "A:C")
    hoja = fuente.get("hoja")
    url = (f"https://sheets.googleapis.com/v4/spreadsheets/{fuente['spreadsheet_id']}/values/"
           f"{(hoja + '!') if hoja else ''}{rango}")
    r = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    r.raise_for_status()
    filas = r.json().get("values", [])
    cab = [c.strip().lower() for c in (filas[0] if filas else [])]
    out = []
    for f in filas[1:]:
        d = dict(zip(cab, f))
        if d.get("email") and str(d.get("activo", "sí")).lower() not in ("no", "0", "false"):
            out.append({"email": d["email"].strip(), "nombre": d.get("nombre", ""), "rol": d.get("rol", "")})
    return out


def _destinatarios(cwp_ctx, lista: str, revisores: bool = False) -> list[dict]:
    lst = _lista(cwp_ctx, lista) or {}
    if revisores:
        base = lst.get("revisores") or []
    elif lst.get("fuente", {}).get("tipo") == "sheets":
        base = _de_hoja(cwp_ctx, lst["fuente"])
    else:
        base = lst.get("destinatarios") or []
    g = Grafo(cwp_ctx)
    bajas = {r[0] for r in g.db.execute("SELECT email_hash FROM bajas WHERE lista IN (?, '*')", (lista,))}
    vistos, out = set(), []
    for d in base:
        email = (d.get("email") or "").strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            continue
        h = email_hash(cwp_ctx, email)
        if h in bajas or h in vistos or d.get("activo") is False:
            continue
        vistos.add(h)
        out.append({"email": email, "nombre": d.get("nombre", ""), "hash": h})
    return out


# --- render --------------------------------------------------------------------------


def render(b: Boletin, g: Grafo, tipo: str, lista: str, bid: str, cwp_ctx) -> tuple[str, str, str]:
    dif = config.difusion(cwp_ctx)
    marca = {"nombre": dif.get("marca", {}).get("nombre", "Argos · Inteligencia"),
             "color": dif.get("marca", {}).get("color", "#1f3a5f")}
    lst = _lista(cwp_ctx, lista) or {}
    orden: list[str] = []
    for s in b.secciones:
        for it in s.items:
            for e in it.evidencias:
                if e not in orden:
                    orden.append(e)
    evid = []
    for e in orden:
        ev = g.evento(e) or {"id": e, "ts": "", "fuente": "?", "titulo": e, "url": None}
        evid.append({"id": e, "fecha": ev["ts"][:10], "fuente": ev["fuente"], "titulo": ev["titulo"], "url": ev.get("url")})
    secciones = []
    for s in b.secciones:
        items = []
        for it in s.items:
            d = it.model_dump()
            d["refs"] = [orden.index(e) + 1 for e in it.evidencias]
            d["expresion"] = expresion(it.probabilidad) if it.probabilidad is not None else None
            items.append(d)
        secciones.append({"titulo": s.titulo, "elementos": items})
    preds = [p for p in (g.prediccion(x) for x in b.predicciones) if p]
    track = g.track_record() if b.incluir_track_record else None
    if track and not track["resueltas"]:
        track = None
    asunto = f"[{marca['nombre']}] {b.titulo}"
    if tipo == "flash":
        asunto = f"[{marca['nombre']} · ALERTA] {b.titulo}"
    periodo = b.desde[:10] if b.desde[:10] == b.hasta[:10] else f"{b.desde[:10]} → {b.hasta[:10]}"
    ctx = dict(b=b, asunto=asunto, preheader=b.resumen[0][:140], marca=marca, etiqueta_tipo=TIPOS.get(tipo, tipo),
               periodo=periodo, lista_nombre=lst.get("nombre", lista), secciones=secciones, evidencias=evid,
               predicciones=preds, track=track, boletin_id=bid, baja=dif.get("baja_url") or
               (f"mailto:{dif['baja_mailto']}?subject=BAJA%20{lista}" if dif.get("baja_mailto") else None),
               colores={"alta": "#b91c1c", "media": "#d97706", "baja": "#6b7280"})
    html = _env.get_template("boletin.html.j2").render(**ctx)
    lineas = [asunto, periodo, "", "EN 60 SEGUNDOS"] + [f"- {r}" for r in b.resumen]
    for s in secciones:
        lineas += ["", s["titulo"].upper()]
        for it in s["elementos"]:
            prob = f" [{it['expresion']}, {round(it['probabilidad']*100)} %]" if it["expresion"] else ""
            lineas += [f"* {it['titular']}{prob}", f"  {it['lectura']}", f"  Qué significa: {it['implicacion']}"]
            if it["accion"]:
                lineas.append(f"  Acción: {it['accion']}")
            lineas.append("  Evidencias: " + " ".join(f"[{r}]" for r in it["refs"]))
    if preds:
        lineas += ["", "PREDICCIONES"] + [f"- {p['enunciado']} ({p['expresion']}, {round(p['probabilidad']*100)} %, {p['fecha_limite']})" for p in preds]
    lineas += ["", "FUENTES"] + [f"[{i}] {e['fecha']} {e['fuente']} {e['titulo']} {e['url'] or ''}" for i, e in enumerate(evid, 1)]
    lineas += ["", f"Elaborado por digital workers y revisado por {b.firma}. No es recomendación de inversión. Ref. {bid}."]
    return asunto, html, "\n".join(lineas)


# --- transporte -----------------------------------------------------------------------


def _mensaje(cwp_ctx, asunto: str, html: str, texto: str, para: dict, lista: str, bid: str) -> EmailMessage:
    dif = config.difusion(cwp_ctx)
    rem = dif.get("remitente") or {}
    m = EmailMessage()
    m["From"] = formataddr((rem.get("nombre", "Argos · Inteligencia"), rem.get("email", "inteligencia@example.com")))
    m["To"] = formataddr((para.get("nombre", ""), para["email"]))
    if rem.get("responder_a"):
        m["Reply-To"] = rem["responder_a"]
    m["Subject"] = asunto
    m["Message-ID"] = make_msgid(domain=(rem.get("email", "x@argos.local").split("@")[1]))
    m["X-Argos-Boletin"] = bid
    if dif.get("baja_mailto"):
        m["List-Unsubscribe"] = f"<mailto:{dif['baja_mailto']}?subject=BAJA%20{lista}>"
    m["List-Id"] = f"{lista}.{tenant_slug(cwp_ctx)}.argos"
    m.set_content(texto)
    m.add_alternative(html, subtype="html")
    return m


def _enviar(cwp_ctx, m: EmailMessage) -> None:
    dif = config.difusion(cwp_ctx)
    transporte = dif.get("transporte", "archivo")
    if transporte == "archivo":  # ensayo: deja el .eml en disco
        d = tenant_dir(cwp_ctx) / "salida"
        d.mkdir(exist_ok=True)
        nombre = re.sub(r"[^a-zA-Z0-9]+", "_", f"{m['X-Argos-Boletin']}_{m['To']}")[:120]
        (d / f"{nombre}.eml").write_bytes(bytes(m))
    elif transporte == "smtp":
        host = config.secreto("IC_SMTP_HOST") or dif.get("smtp", {}).get("host")
        port = int(config.secreto("IC_SMTP_PORT") or dif.get("smtp", {}).get("port", 587))
        with smtplib.SMTP(host, port, timeout=30) as s:
            s.starttls(context=ssl.create_default_context())
            if config.secreto("IC_SMTP_USER"):
                s.login(config.secreto("IC_SMTP_USER"), config.secreto("IC_SMTP_PASSWORD") or "")
            s.send_message(m)
    elif transporte == "gmail":
        token = google_token(cwp_ctx)
        if not token:
            raise RuntimeError("la empresa no tiene Google conectado (Empresa → Integraciones)")
        raw = base64.urlsafe_b64encode(bytes(m)).decode()
        r = httpx.post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                       headers={"Authorization": f"Bearer {token}"}, json={"raw": raw}, timeout=30)
        r.raise_for_status()
    elif transporte == "m365":
        tok = httpx.post(
            f"https://login.microsoftonline.com/{config.secreto('IC_M365_TENANT_ID')}/oauth2/v2.0/token",
            data={"client_id": config.secreto("IC_M365_CLIENT_ID"), "client_secret": config.secreto("IC_M365_CLIENT_SECRET"),
                  "scope": "https://graph.microsoft.com/.default", "grant_type": "client_credentials"},
            timeout=30)
        tok.raise_for_status()
        remitente = (dif.get("remitente") or {})["email"]
        r = httpx.post(f"https://graph.microsoft.com/v1.0/users/{remitente}/sendMail",
                       headers={"Authorization": f"Bearer {tok.json()['access_token']}", "Content-Type": "text/plain"},
                       content=base64.b64encode(bytes(m)), timeout=30)
        r.raise_for_status()
    else:
        raise RuntimeError(f"transporte desconocido: {transporte}")


# --- tools --------------------------------------------------------------------------------


@mcp.tool()
@tenant_tool
def listas_obtener(cwp_ctx: dict | None = None) -> dict:
    """Listas de distribución disponibles: nombre, tipos de boletín admitidos y nº de
    destinatarios activos. No devuelve direcciones de correo. [lectura]"""
    out = {}
    for k, v in (config.listas(cwp_ctx).get("listas") or {}).items():
        try:
            n = len(_destinatarios(cwp_ctx, k))
        except Exception as e:  # hoja no accesible
            n = f"error: {e}"
        out[k] = {"nombre": v.get("nombre", k), "descripcion": v.get("descripcion", ""),
                  "tipos": v.get("tipos", list(TIPOS)), "destinatarios": n,
                  "revisores": len(v.get("revisores") or [])}
    return {"listas": out}


@mcp.tool()
@tenant_tool
def boletin_preparar(tipo: str, lista: str, boletin: dict, cwp_ctx: dict | None = None) -> dict:
    """Crea un borrador de boletín a partir del contrato JSON (titulo, desde, hasta,
    resumen[], secciones[{titulo, items[{titular, lectura, implicacion, accion,
    probabilidad, prioridad, entidades[], evidencias[EV-…]}]}], predicciones[P-…],
    incluir_track_record, firma). Valida, renderiza HTML y texto y devuelve el id y
    la vista previa en texto. No envía nada. [interna]"""
    if tipo not in TIPOS:
        return {"ok": False, "error": f"tipo no válido; usa uno de {list(TIPOS)}"}
    lst = _lista(cwp_ctx, lista)
    if not lst:
        return {"ok": False, "error": f"la lista «{lista}» no existe"}
    if tipo not in lst.get("tipos", list(TIPOS)):
        return {"ok": False, "error": f"la lista «{lista}» no admite boletines «{tipo}»"}
    try:
        b = Boletin.model_validate(boletin)
    except ValidationError as e:
        return {"ok": False, "error": "contrato no válido", "detalle": json.loads(e.json())}
    g = Grafo(cwp_ctx)
    with g.db:
        bid = g._nuevo_id("boletines", "B")
        asunto, html, texto = render(b, g, tipo, lista, bid, cwp_ctx)
        g.db.execute("INSERT INTO boletines(id,tipo,lista,payload,asunto,html,texto,creado) VALUES(?,?,?,?,?,?,?,?)",
                     (bid, tipo, lista, b.model_dump_json(), asunto, html, texto, ahora()))
    return {"ok": True, "boletin_id": bid, "estado": "borrador", "asunto": asunto, "vista_previa": texto[:6000]}


@mcp.tool()
@tenant_tool
def boletin_verificar(boletin_id: str, cwp_ctx: dict | None = None) -> dict:
    """Comprobaciones deterministas antes del envío: evidencias y entidades existen,
    sin datos personales, sin certezas absolutas ni recomendaciones de inversión,
    predicciones abiertas y lista con destinatarios. Si pasa, el boletín queda
    «verificado» y puede pedirse su envío. [interna]"""
    g = Grafo(cwp_ctx)
    r = g.fila(g.db.execute("SELECT * FROM boletines WHERE id=?", (boletin_id,)).fetchone())
    if not r:
        return {"ok": False, "error": "boletín inexistente"}
    if r["estado"] == "enviado":
        return {"ok": False, "error": "el boletín ya se envió"}
    b = Boletin.model_validate(r["payload"])
    v = verificar(b, g, r["lista"], cwp_ctx)
    estado = "verificado" if v["ok"] else "borrador"
    g.db.execute("UPDATE boletines SET estado=?, verificacion=? WHERE id=?",
                 (estado, json.dumps(v, ensure_ascii=False), boletin_id))
    g.db.commit()
    return {"boletin_id": boletin_id, "estado": estado, **v}


@mcp.tool()
@tenant_tool
def boletin_obtener(boletin_id: str, formato: str = "texto", cwp_ctx: dict | None = None) -> dict:
    """Devuelve un boletín (texto o html), su estado y su verificación. [lectura]"""
    g = Grafo(cwp_ctx)
    r = g.fila(g.db.execute("SELECT * FROM boletines WHERE id=?", (boletin_id,)).fetchone())
    if not r:
        return {"ok": False, "error": "boletín inexistente"}
    return {"boletin_id": r["id"], "tipo": r["tipo"], "lista": r["lista"], "estado": r["estado"],
            "asunto": r["asunto"], "verificacion": r["verificacion"], "envio": r["envio"],
            "contenido": r["html"] if formato == "html" else r["texto"]}


@mcp.tool()
@tenant_tool
def boletin_enviar_prueba(boletin_id: str, cwp_ctx: dict | None = None) -> dict:
    """Envía el boletín verificado solo a los revisores de su lista (prueba interna). [externa]"""
    return _envio(boletin_id, cwp_ctx, revisores=True)


@mcp.tool()
@tenant_tool
def boletin_enviar(boletin_id: str, cwp_ctx: dict | None = None) -> dict:
    """Envía el boletín verificado a todos los destinatarios activos de su lista
    (excluidas las bajas). Requiere aprobación humana en CWP. Idempotente: no
    reenvía a quien ya lo recibió. [externa]"""
    return _envio(boletin_id, cwp_ctx, revisores=False)


def _envio(boletin_id: str, cwp_ctx, revisores: bool) -> dict:
    g = Grafo(cwp_ctx)
    r = g.fila(g.db.execute("SELECT * FROM boletines WHERE id=?", (boletin_id,)).fetchone())
    if not r:
        return {"ok": False, "error": "boletín inexistente"}
    if r["estado"] not in ("verificado", "enviado") or (r["estado"] == "enviado" and revisores):
        return {"ok": False, "error": f"estado «{r['estado']}»: ejecuta boletin_verificar antes de enviar"}
    b = Boletin.model_validate(r["payload"])
    v = verificar(b, g, r["lista"], cwp_ctx)  # se repite por si cambió algo
    if not v["ok"]:
        return {"ok": False, "error": "la verificación ya no pasa", "errores": v["errores"]}
    dif = config.difusion(cwp_ctx)
    tope = int(dif.get("max_destinatarios", 500))
    dest = _destinatarios(cwp_ctx, r["lista"], revisores=revisores)
    if not dest:
        return {"ok": False, "error": "no hay destinatarios"}
    if len(dest) > tope:
        return {"ok": False, "error": f"{len(dest)} destinatarios superan el tope de {tope}"}
    enviados, fallos, omitidos = 0, [], 0
    for d in dest:
        clave = d["hash"] if not revisores else "prueba:" + d["hash"]
        ya = g.db.execute("SELECT estado FROM envios WHERE boletin_id=? AND destinatario_hash=?",
                          (boletin_id, clave)).fetchone()
        if ya and ya[0] == "enviado" and not revisores:
            omitidos += 1
            continue
        asunto = ("[PRUEBA] " if revisores else "") + r["asunto"]
        try:
            _enviar(cwp_ctx, _mensaje(cwp_ctx, asunto, r["html"], r["texto"], d, r["lista"], boletin_id))
            g.db.execute("INSERT OR REPLACE INTO envios VALUES(?,?,?,?,?)", (boletin_id, clave, ahora(), "enviado", None))
            enviados += 1
        except Exception as e:  # se registra y sigue
            g.db.execute("INSERT OR REPLACE INTO envios VALUES(?,?,?,?,?)", (boletin_id, clave, ahora(), "error", str(e)[:300]))
            fallos.append(str(e)[:200])
        g.db.commit()
    resumen = {"enviados": enviados, "errores": len(fallos), "omitidos": omitidos,
               "transporte": dif.get("transporte", "archivo"), "revisores": revisores, "en": ahora()}
    if not revisores and enviados:
        g.db.execute("UPDATE boletines SET estado='enviado', enviado_en=?, envio=? WHERE id=?",
                     (ahora(), json.dumps(resumen), boletin_id))
        g.db.commit()
    return {"ok": not fallos, "boletin_id": boletin_id, **resumen, "detalle_errores": fallos[:5]}


@mcp.tool()
@tenant_tool
def suscripcion_baja(email: str, lista: str = "*", cwp_ctx: dict | None = None) -> dict:
    """Registra la baja de una dirección (en una lista o en todas con «*»). Solo
    para peticiones de baja recibidas del propio destinatario. [interna]"""
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
        return {"ok": False, "error": "email no válido"}
    g = Grafo(cwp_ctx)
    g.db.execute("INSERT OR IGNORE INTO bajas VALUES(?,?,?)", (email_hash(cwp_ctx, email), lista, ahora()))
    g.db.commit()
    return {"ok": True, "lista": lista}


@mcp.tool()
@tenant_tool
def boletines_listar(estado: str | None = None, limite: int = 20, cwp_ctx: dict | None = None) -> dict:
    """Últimos boletines con estado, lista y resultado del envío. [lectura]"""
    g = Grafo(cwp_ctx)
    q, a = "SELECT id,tipo,lista,asunto,estado,creado,enviado_en,envio FROM boletines", []
    if estado:
        q += " WHERE estado=?"; a.append(estado)
    q += " ORDER BY creado DESC LIMIT ?"; a.append(min(limite, 100))
    return {"boletines": [g.fila(x) for x in g.db.execute(q, a)]}


if __name__ == "__main__":
    arrancar(mcp)
