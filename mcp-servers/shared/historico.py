"""Histórico del sistema de publicación (WordPress, Instagram, TikTok y YouTube) en la BD de contenidos.

Vive en el mismo fichero SQLite que el backlog (``<CONTENIDOS_DIR>/<empresa>/contenidos.db``) y,
como el resto, aislado por departamento (columna ``vertical`` = id del departamento).

Tablas:
- ``hist_publicaciones``: una fila por publicación de cada plataforma (o de las colas locales de
  CWP): ficha, estado, fechas, hashtags/categorías, vínculo con la pieza del backlog y el JSON
  original de la plataforma.
- ``hist_metricas``: foto diaria de las métricas de cada publicación (una fila por día; el mismo
  día se sobrescribe), para ver la evolución.
- ``hist_comentarios``: comentarios con autor, texto, fecha y si están respondidos.
- ``hist_sync``: última sincronización completa e incremental por plataforma, totales y errores.

Los MCP de cada plataforma escriben aquí (``*_sincronizar_historico``) y MCP-CONTENIDOS lo consulta
(``historico_*``). Nada pasa por hojas de cálculo.
"""
from __future__ import annotations

import difflib
import json
import re
import sqlite3
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

from shared import contenidos as C

PLATAFORMAS_HIST = ("wordpress", "instagram", "tiktok", "youtube")
_CODIGO_RE = re.compile(r"\b([A-Z]{2,5}-\d{4}-\d{4})\b")
_HASHTAG_RE = re.compile(r"#([\wáéíóúüñÁÉÍÓÚÜÑ]+)")


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _ahora() -> str:
    return datetime.now(UTC).isoformat()


def _hoy() -> str:
    return datetime.now(UTC).date().isoformat()


def _esquema(db: sqlite3.Connection) -> None:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS hist_publicaciones (
            vertical TEXT NOT NULL, plataforma TEXT NOT NULL, id_externo TEXT NOT NULL,
            origen TEXT NOT NULL DEFAULT 'plataforma', tipo TEXT NOT NULL DEFAULT '',
            titulo TEXT NOT NULL DEFAULT '', texto TEXT NOT NULL DEFAULT '', url TEXT NOT NULL DEFAULT '',
            slug TEXT NOT NULL DEFAULT '', estado TEXT NOT NULL DEFAULT '',
            publicado_en TEXT, programado_en TEXT, modificado_en TEXT, duracion TEXT NOT NULL DEFAULT '',
            etiquetas TEXT NOT NULL DEFAULT '[]', pieza_id TEXT, pieza_codigo TEXT, vinculo TEXT,
            metricas TEXT NOT NULL DEFAULT '{}', comentarios_total INTEGER, datos TEXT NOT NULL DEFAULT '{}',
            primera_vez TEXT NOT NULL, ultima_sync TEXT NOT NULL,
            PRIMARY KEY (vertical, plataforma, id_externo)
        );
        CREATE INDEX IF NOT EXISTS hist_pub_estado ON hist_publicaciones(vertical, plataforma, estado);
        CREATE INDEX IF NOT EXISTS hist_pub_fecha ON hist_publicaciones(vertical, publicado_en);
        CREATE INDEX IF NOT EXISTS hist_pub_pieza ON hist_publicaciones(vertical, pieza_codigo);
        CREATE TABLE IF NOT EXISTS hist_metricas (
            vertical TEXT NOT NULL, plataforma TEXT NOT NULL, id_externo TEXT NOT NULL, fecha TEXT NOT NULL,
            metricas TEXT NOT NULL, capturado_en TEXT NOT NULL,
            PRIMARY KEY (vertical, plataforma, id_externo, fecha)
        );
        CREATE TABLE IF NOT EXISTS hist_comentarios (
            vertical TEXT NOT NULL, plataforma TEXT NOT NULL, id_externo TEXT NOT NULL,
            publicacion_id TEXT NOT NULL DEFAULT '', padre TEXT NOT NULL DEFAULT '',
            autor TEXT NOT NULL DEFAULT '', texto TEXT NOT NULL DEFAULT '', fecha TEXT,
            me_gusta INTEGER, respuestas INTEGER NOT NULL DEFAULT 0, respondido INTEGER NOT NULL DEFAULT 0,
            estado TEXT NOT NULL DEFAULT '', datos TEXT NOT NULL DEFAULT '{}', ultima_sync TEXT NOT NULL,
            PRIMARY KEY (vertical, plataforma, id_externo)
        );
        CREATE INDEX IF NOT EXISTS hist_com_pub ON hist_comentarios(vertical, plataforma, publicacion_id);
        CREATE INDEX IF NOT EXISTS hist_com_pend ON hist_comentarios(vertical, respondido, fecha);
        CREATE TABLE IF NOT EXISTS hist_sync (
            vertical TEXT NOT NULL, plataforma TEXT NOT NULL, estado TEXT NOT NULL DEFAULT '',
            ultima_completa TEXT, ultima_incremental TEXT, inicio TEXT, fin TEXT,
            totales TEXT NOT NULL DEFAULT '{}', error TEXT, trabajo TEXT,
            PRIMARY KEY (vertical, plataforma)
        );
    """)


@contextmanager
def conexion(tenant: str) -> Iterator[sqlite3.Connection]:
    """Conexión a la BD de contenidos de la empresa con el esquema del histórico creado."""
    with C._conexion(tenant) as db:  # noqa: SLF001 — mismo fichero, mismo cerrojo y mismas migraciones
        db.execute("PRAGMA busy_timeout = 30000")
        _esquema(db)
        yield db


# ─────────────────────────── escritura (la usan los MCP de plataforma) ───────────────────────────


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def hashtags(texto: str) -> list[str]:
    return sorted({h.lower() for h in _HASHTAG_RE.findall(texto or "")})


def guardar_publicacion(db: sqlite3.Connection, vertical: str, plataforma: str, pub: dict[str, Any]) -> bool:
    """Inserta o actualiza una publicación. Devuelve True si era nueva.

    ``pub``: id_externo, origen, tipo, titulo, texto, url, slug, estado, publicado_en, programado_en,
    modificado_en, duracion, etiquetas (lista), metricas (dict), comentarios_total, datos (dict).
    """
    ahora = _ahora()
    ide = str(pub["id_externo"])
    previa = db.execute(
        "SELECT primera_vez FROM hist_publicaciones WHERE vertical=? AND plataforma=? AND id_externo=?",
        (vertical, plataforma, ide),
    ).fetchone()
    fila = {
        "origen": pub.get("origen") or "plataforma", "tipo": pub.get("tipo") or "",
        "titulo": (pub.get("titulo") or "")[:500], "texto": pub.get("texto") or "", "url": pub.get("url") or "",
        "slug": pub.get("slug") or "", "estado": pub.get("estado") or "",
        "publicado_en": pub.get("publicado_en"), "programado_en": pub.get("programado_en"),
        "modificado_en": pub.get("modificado_en"), "duracion": str(pub.get("duracion") or ""),
        "etiquetas": _json(pub.get("etiquetas") or []), "metricas": _json(pub.get("metricas") or {}),
        "comentarios_total": pub.get("comentarios_total"), "datos": _json(pub.get("datos") or {}),
    }
    if previa:
        sets = ", ".join(f"{k}=?" for k in fila)
        db.execute(
            f"UPDATE hist_publicaciones SET {sets}, ultima_sync=? WHERE vertical=? AND plataforma=? AND id_externo=?",
            (*fila.values(), ahora, vertical, plataforma, ide),
        )
    else:
        cols = ", ".join(fila)
        marcas = ", ".join("?" for _ in fila)
        db.execute(
            f"INSERT INTO hist_publicaciones (vertical, plataforma, id_externo, {cols}, primera_vez, ultima_sync) "
            f"VALUES (?, ?, ?, {marcas}, ?, ?)",
            (vertical, plataforma, ide, *fila.values(), ahora, ahora),
        )
    if pub.get("metricas"):
        guardar_metricas(db, vertical, plataforma, ide, pub["metricas"])
    return previa is None


def guardar_metricas(db: sqlite3.Connection, vertical: str, plataforma: str, id_externo: str,
                     metricas: dict[str, Any]) -> None:
    """Foto del día de las métricas (el mismo día se sobrescribe)."""
    limpias = {k: v for k, v in (metricas or {}).items() if v is not None}
    if not limpias:
        return
    db.execute(
        "INSERT INTO hist_metricas (vertical, plataforma, id_externo, fecha, metricas, capturado_en) "
        "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(vertical, plataforma, id_externo, fecha) "
        "DO UPDATE SET metricas=excluded.metricas, capturado_en=excluded.capturado_en",
        (vertical, plataforma, str(id_externo), _hoy(), _json(limpias), _ahora()),
    )
    db.execute(
        "UPDATE hist_publicaciones SET metricas=? WHERE vertical=? AND plataforma=? AND id_externo=?",
        (_json(limpias), vertical, plataforma, str(id_externo)),
    )


def guardar_comentario(db: sqlite3.Connection, vertical: str, plataforma: str, com: dict[str, Any]) -> bool:
    """Inserta o actualiza un comentario. Devuelve True si era nuevo."""
    ide = str(com["id_externo"])
    nuevo = db.execute(
        "SELECT 1 FROM hist_comentarios WHERE vertical=? AND plataforma=? AND id_externo=?",
        (vertical, plataforma, ide),
    ).fetchone() is None
    respuestas = int(com.get("respuestas") or 0)
    db.execute(
        "INSERT INTO hist_comentarios (vertical, plataforma, id_externo, publicacion_id, padre, autor, texto, fecha, "
        "me_gusta, respuestas, respondido, estado, datos, ultima_sync) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
        "ON CONFLICT(vertical, plataforma, id_externo) DO UPDATE SET publicacion_id=excluded.publicacion_id, "
        "padre=excluded.padre, autor=excluded.autor, texto=excluded.texto, fecha=excluded.fecha, "
        "me_gusta=excluded.me_gusta, respuestas=excluded.respuestas, "
        "respondido=MAX(hist_comentarios.respondido, excluded.respondido), estado=excluded.estado, "
        "datos=excluded.datos, ultima_sync=excluded.ultima_sync",
        (vertical, plataforma, ide, str(com.get("publicacion_id") or ""), str(com.get("padre") or ""),
         com.get("autor") or "", com.get("texto") or "", com.get("fecha"), com.get("me_gusta"), respuestas,
         1 if com.get("respondido") else 0, com.get("estado") or "", _json(com.get("datos") or {}),
         _ahora()),
    )
    return nuevo


def marcar_respondidos(db: sqlite3.Connection, vertical: str, plataforma: str, autor_cuenta: str = "") -> int:
    """Marca como respondidos los comentarios con una respuesta (hijo) de la propia cuenta.

    Sin ``autor_cuenta`` (no se pudo saber el nombre de la cuenta) vale cualquier respuesta.
    """
    if not autor_cuenta:
        q = ("UPDATE hist_comentarios SET respondido=1 WHERE vertical=? AND plataforma=? AND respondido=0 AND "
             "id_externo IN (SELECT padre FROM hist_comentarios WHERE vertical=? AND plataforma=? AND padre<>'')")
        return db.execute(q, (vertical, plataforma, vertical, plataforma)).rowcount
    cuenta = autor_cuenta.strip().lstrip("@").lower()
    q = ("UPDATE hist_comentarios SET respondido=1 WHERE vertical=? AND plataforma=? AND respondido=0 AND "
         "id_externo IN (SELECT padre FROM hist_comentarios WHERE vertical=? AND plataforma=? AND padre<>'' "
         "AND ltrim(lower(autor), '@')=?)")
    return db.execute(q, (vertical, plataforma, vertical, plataforma, cuenta)).rowcount


def estado_sync(db: sqlite3.Connection, vertical: str, plataforma: str) -> dict[str, Any]:
    row = db.execute("SELECT * FROM hist_sync WHERE vertical=? AND plataforma=?", (vertical, plataforma)).fetchone()
    if not row:
        return {"plataforma": plataforma, "estado": "nunca", "ultima_completa": None, "ultima_incremental": None}
    out = dict(row)
    out["totales"] = json.loads(out.get("totales") or "{}")
    out.pop("vertical", None)
    return out


def marcar_sync(db: sqlite3.Connection, vertical: str, plataforma: str, *, estado: str, completa: bool = False,
                totales: dict[str, Any] | None = None, error: str | None = None, trabajo: str | None = None,
                inicio: bool = False) -> None:
    ahora = _ahora()
    db.execute("INSERT OR IGNORE INTO hist_sync (vertical, plataforma) VALUES (?, ?)", (vertical, plataforma))
    if inicio:
        db.execute("UPDATE hist_sync SET estado=?, inicio=?, fin=NULL, error=NULL, trabajo=? WHERE vertical=? AND plataforma=?",
                   (estado, ahora, trabajo, vertical, plataforma))
        return
    campo = "ultima_completa" if completa else "ultima_incremental"
    sets = "estado=?, fin=?, totales=?, error=?"
    vals: list[Any] = [estado, ahora, _json(totales or {}), error]
    if estado == "ok":
        sets += f", {campo}=?"
        vals.append(ahora)
        if completa:  # una completa también vale como incremental
            sets += ", ultima_incremental=?"
            vals.append(ahora)
    db.execute(f"UPDATE hist_sync SET {sets} WHERE vertical=? AND plataforma=?", (*vals, vertical, plataforma))


def desde_incremental(db: sqlite3.Connection, vertical: str, plataforma: str, margen_dias: int = 2) -> datetime | None:
    """Fecha desde la que pedir cambios (última sincronización correcta − margen) o None si nunca."""
    st = estado_sync(db, vertical, plataforma)
    ref = st.get("ultima_incremental") or st.get("ultima_completa")
    if not ref:
        return None
    try:
        return datetime.fromisoformat(ref) - timedelta(days=margen_dias)
    except ValueError:
        return None


# ─────────────────────────── vínculo con las piezas del backlog ───────────────────────────


def vincular_piezas(db: sqlite3.Connection, vertical: str, plataforma: str | None = None) -> dict[str, int]:
    """Casa publicaciones sin pieza con su pieza del backlog.

    Orden: (1) id de plataforma registrado por CWP al publicar (tabla publicaciones, emisiones y
    ids/url de la pieza); (2) código <PREFIJO>-AAAA-nnnn en el texto o el título; (3) URL o slug;
    (4) título muy parecido (≥ 0,88). Nunca pisa un vínculo manual.
    """
    piezas = db.execute("SELECT id, codigo, titulo, datos FROM piezas WHERE vertical=?", (vertical,)).fetchall()
    if not piezas:
        return {"vinculadas": 0, "pendientes": 0}
    por_codigo = {p["codigo"]: p for p in piezas if p["codigo"]}
    por_extid: dict[str, Any] = {}
    por_url: dict[str, Any] = {}
    for p in piezas:
        try:
            d = json.loads(p["datos"] or "{}")
        except json.JSONDecodeError:
            d = {}
        for v in (d.get("ids") or {}).values() if isinstance(d.get("ids"), dict) else []:
            if v:
                por_extid[str(v)] = p
        for k in ("url_publicada", "url", "wordpress_url"):
            if isinstance(d.get(k), str) and d[k]:
                por_url[d[k].rstrip("/")] = p
        if d.get("wordpress_id"):
            por_extid[str(d["wordpress_id"])] = p
    for r in db.execute("SELECT pieza_id, id_plataforma FROM publicaciones WHERE vertical=? AND id_plataforma IS NOT NULL",
                        (vertical,)).fetchall():
        p = next((x for x in piezas if x["id"] == r["pieza_id"]), None)
        if p:
            por_extid[str(r["id_plataforma"])] = p
    for r in db.execute("SELECT pieza_id, datos FROM registros WHERE vertical=? AND tipo='emision'", (vertical,)).fetchall():
        try:
            d = json.loads(r["datos"] or "{}")
        except json.JSONDecodeError:
            continue
        cod = d.get("pieza") or r["pieza_id"]
        p = por_codigo.get(cod) or next((x for x in piezas if x["id"] == r["pieza_id"]), None)
        if not p:
            continue
        if d.get("id_externo"):
            por_extid[str(d["id_externo"])] = p
        if d.get("url"):
            por_url[str(d["url"]).rstrip("/")] = p
    titulos = [(p, _norm(p["titulo"])) for p in piezas]

    sql = "SELECT plataforma, id_externo, titulo, texto, url, slug FROM hist_publicaciones WHERE vertical=? AND " \
          "(pieza_id IS NULL OR vinculo IN ('titulo', 'url', 'codigo'))"
    args: list[Any] = [vertical]
    if plataforma:
        sql += " AND plataforma=?"
        args.append(plataforma)
    vinculadas = pendientes = 0
    for h in db.execute(sql, args).fetchall():
        pieza, metodo = None, None
        if h["id_externo"] in por_extid:
            pieza, metodo = por_extid[h["id_externo"]], "id_plataforma"
        if not pieza:
            m = _CODIGO_RE.search(f"{h['titulo']} {h['texto']}")
            if m and m.group(1) in por_codigo:
                pieza, metodo = por_codigo[m.group(1)], "codigo"
        if not pieza and h["url"] and h["url"].rstrip("/") in por_url:
            pieza, metodo = por_url[h["url"].rstrip("/")], "url"
        if not pieza:
            t = _norm(h["titulo"] or (h["texto"] or "")[:120])
            if len(t) >= 12:
                mejor = max(titulos, key=lambda pt: difflib.SequenceMatcher(None, t, pt[1]).ratio(), default=None)
                if mejor and difflib.SequenceMatcher(None, t, mejor[1]).ratio() >= 0.88:
                    pieza, metodo = mejor[0], "titulo"
        if pieza:
            db.execute("UPDATE hist_publicaciones SET pieza_id=?, pieza_codigo=?, vinculo=? "
                       "WHERE vertical=? AND plataforma=? AND id_externo=? AND (vinculo IS NULL OR vinculo<>'manual')",
                       (pieza["id"], pieza["codigo"], metodo, vertical, h["plataforma"], h["id_externo"]))
            vinculadas += 1
        else:
            pendientes += 1
    return {"vinculadas": vinculadas, "pendientes": pendientes}


# ─────────────────────────── consultas (MCP-CONTENIDOS) ───────────────────────────


def _fila(row: sqlite3.Row, *, con_datos: bool = False) -> dict[str, Any]:
    d = dict(row)
    d.pop("vertical", None)
    for k in ("etiquetas", "metricas"):
        try:
            d[k] = json.loads(d.get(k) or ("[]" if k == "etiquetas" else "{}"))
        except json.JSONDecodeError:
            pass
    datos = d.pop("datos", "{}")
    if con_datos:
        try:
            d["datos"] = json.loads(datos or "{}")
        except json.JSONDecodeError:
            d["datos"] = {}
    if not con_datos and d.get("texto") and len(d["texto"]) > 280:
        d["texto"] = d["texto"][:280] + "…"
    return d


def listar(tenant: str, vertical: str, *, plataforma: str = "", estado: str = "", desde: str = "", hasta: str = "",
           pieza: str = "", texto: str = "", sin_pieza: bool = False, orden: str = "fecha", limite: int = 50,
           desplazamiento: int = 0) -> dict[str, Any]:
    plataforma = (plataforma or "").strip().lower()
    if plataforma and plataforma not in PLATAFORMAS_HIST:
        raise ValueError(f"plataforma debe ser una de {PLATAFORMAS_HIST}")
    where, args = ["vertical=?"], [vertical]
    if plataforma:
        where.append("plataforma=?"); args.append(plataforma)
    if estado:
        where.append("lower(estado)=lower(?)"); args.append(estado)
    if desde:
        where.append("coalesce(publicado_en, programado_en, primera_vez) >= ?"); args.append(desde)
    if hasta:
        where.append("coalesce(publicado_en, programado_en, primera_vez) <= ?"); args.append(hasta + "T23:59:59")
    if pieza:
        where.append("(pieza_codigo=? OR pieza_id=?)"); args += [pieza, pieza]
    if sin_pieza:
        where.append("pieza_id IS NULL")
    if texto:
        where.append("(titulo LIKE ? OR texto LIKE ? OR url LIKE ?)"); args += [f"%{texto}%"] * 3
    ordenes = {
        "fecha": "coalesce(publicado_en, programado_en, primera_vez) DESC",
        "vistas": "CAST(coalesce(json_extract(metricas,'$.vistas'), json_extract(metricas,'$.views'), 0) AS INTEGER) DESC",
        "interacciones": "CAST(coalesce(json_extract(metricas,'$.interacciones'), 0) AS INTEGER) DESC",
    }
    lim = max(1, min(int(limite or 50), 200))
    with conexion(tenant) as db:
        total = db.execute(f"SELECT count(*) FROM hist_publicaciones WHERE {' AND '.join(where)}", args).fetchone()[0]
        rows = db.execute(
            f"SELECT * FROM hist_publicaciones WHERE {' AND '.join(where)} ORDER BY {ordenes.get(orden, ordenes['fecha'])} "
            f"LIMIT ? OFFSET ?", (*args, lim, max(0, int(desplazamiento or 0))),
        ).fetchall()
        return {"total": total, "devueltas": len(rows), "publicaciones": [_fila(r) for r in rows]}


def ver(tenant: str, vertical: str, plataforma: str, id_externo: str, dias_metricas: int = 90) -> dict[str, Any]:
    with conexion(tenant) as db:
        row = db.execute("SELECT * FROM hist_publicaciones WHERE vertical=? AND plataforma=? AND id_externo=?",
                         (vertical, plataforma, str(id_externo))).fetchone()
        if not row:
            raise ValueError("No está en el histórico (¿falta sincronizar?)")
        desde = (datetime.now(UTC).date() - timedelta(days=max(1, int(dias_metricas or 90)))).isoformat()
        serie = [{"fecha": r["fecha"], **json.loads(r["metricas"])} for r in db.execute(
            "SELECT fecha, metricas FROM hist_metricas WHERE vertical=? AND plataforma=? AND id_externo=? AND fecha>=? "
            "ORDER BY fecha", (vertical, plataforma, str(id_externo), desde)).fetchall()]
        coms = [dict(r) for r in db.execute(
            "SELECT id_externo, padre, autor, texto, fecha, me_gusta, respuestas, respondido, estado FROM hist_comentarios "
            "WHERE vertical=? AND plataforma=? AND publicacion_id=? ORDER BY fecha DESC LIMIT 100",
            (vertical, plataforma, str(id_externo))).fetchall()]
        return {"publicacion": _fila(row, con_datos=True), "evolucion_metricas": serie, "comentarios": coms}


def comentarios(tenant: str, vertical: str, *, plataforma: str = "", sin_responder: bool = True, desde: str = "",
                limite: int = 50) -> dict[str, Any]:
    where, args = ["vertical=?", "padre=''"], [vertical]
    if plataforma:
        where.append("plataforma=?"); args.append(plataforma)
    if sin_responder:
        where.append("respondido=0")
    if desde:
        where.append("fecha >= ?"); args.append(desde)
    with conexion(tenant) as db:
        total = db.execute(f"SELECT count(*) FROM hist_comentarios WHERE {' AND '.join(where)}", args).fetchone()[0]
        rows = db.execute(f"SELECT plataforma, id_externo, publicacion_id, autor, texto, fecha, me_gusta, respuestas, respondido "
                          f"FROM hist_comentarios WHERE {' AND '.join(where)} ORDER BY fecha DESC LIMIT ?",
                          (*args, max(1, min(int(limite or 50), 200)))).fetchall()
        return {"total": total, "comentarios": [dict(r) for r in rows]}


def resumen(tenant: str, vertical: str) -> dict[str, Any]:
    with conexion(tenant) as db:
        por_plat: dict[str, Any] = {}
        for plat in PLATAFORMAS_HIST:
            estados = {r[0] or "?": r[1] for r in db.execute(
                "SELECT estado, count(*) FROM hist_publicaciones WHERE vertical=? AND plataforma=? GROUP BY estado",
                (vertical, plat)).fetchall()}
            if not estados and estado_sync(db, vertical, plat)["estado"] == "nunca":
                por_plat[plat] = {"sincronizada": False}
                continue
            fila = db.execute(
                "SELECT count(*), sum(pieza_id IS NULL), max(publicado_en), min(publicado_en) FROM hist_publicaciones "
                "WHERE vertical=? AND plataforma=?", (vertical, plat)).fetchone()
            pend = db.execute("SELECT count(*) FROM hist_comentarios WHERE vertical=? AND plataforma=? AND padre='' "
                              "AND respondido=0", (vertical, plat)).fetchone()[0]
            prox = [dict(r) for r in db.execute(
                "SELECT id_externo, titulo, programado_en, origen, estado FROM hist_publicaciones WHERE vertical=? "
                "AND plataforma=? AND programado_en >= ? ORDER BY programado_en LIMIT 5", (vertical, plat, _ahora())).fetchall()]
            errores = [dict(r) for r in db.execute(
                "SELECT id_externo, titulo, estado, programado_en FROM hist_publicaciones WHERE vertical=? AND plataforma=? "
                "AND lower(estado) IN ('error', 'fallida', 'failed') ORDER BY ultima_sync DESC LIMIT 5", (vertical, plat)).fetchall()]
            por_plat[plat] = {
                "sincronizada": True, "total": fila[0], "por_estado": estados, "sin_pieza": fila[1] or 0,
                "primera_publicacion": fila[3], "ultima_publicacion": fila[2], "comentarios_sin_responder": pend,
                "proximas_programadas": prox, "errores": errores, "sync": estado_sync(db, vertical, plat),
            }
        return {"plataformas": por_plat}


def vincular_manual(tenant: str, vertical: str, plataforma: str, id_externo: str, pieza: str) -> dict[str, Any]:
    pid = C.resolver_pieza_id(tenant, vertical, pieza) if pieza else None
    with conexion(tenant) as db:
        codigo = None
        if pid:
            r = db.execute("SELECT codigo FROM piezas WHERE id=? AND vertical=?", (pid, vertical)).fetchone()
            codigo = r["codigo"] if r else None
        n = db.execute("UPDATE hist_publicaciones SET pieza_id=?, pieza_codigo=?, vinculo=? WHERE vertical=? AND "
                       "plataforma=? AND id_externo=?", (pid, codigo, "manual" if pid else None, vertical, plataforma,
                                                         str(id_externo))).rowcount
        if not n:
            raise ValueError("No está en el histórico")
        return {"plataforma": plataforma, "id_externo": id_externo, "pieza": codigo or pid}
