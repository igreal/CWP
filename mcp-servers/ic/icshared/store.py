"""Grafo temporal de mercado de cada empresa (SQLite por empresa).

Entidades, relaciones, eventos con procedencia, hipótesis (ACH), predicciones
calibradas, perfiles de competidor, wargames y boletines. Todo lo numérico
(relevancia, Brier, calibración) se calcula aquí de forma determinista: el
modelo nunca calcula.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import UTC, datetime
from typing import Any

from .ctx import tenant_dir

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS entidades(
  id TEXT PRIMARY KEY, tipo TEXT NOT NULL, nombre TEXT NOT NULL, alias TEXT DEFAULT '[]',
  ids TEXT DEFAULT '{}', nivel TEXT DEFAULT 'competidor_directo', sector TEXT,
  creado TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS relaciones(
  id INTEGER PRIMARY KEY AUTOINCREMENT, origen TEXT NOT NULL, destino TEXT NOT NULL,
  tipo TEXT NOT NULL, desde TEXT, hasta TEXT, evento_id TEXT,
  UNIQUE(origen, destino, tipo, desde));
CREATE TABLE IF NOT EXISTS eventos(
  id TEXT PRIMARY KEY, ts TEXT NOT NULL, detectado TEXT NOT NULL, entidad_id TEXT,
  capa TEXT NOT NULL, tipo TEXT NOT NULL, titulo TEXT NOT NULL, resumen TEXT,
  url TEXT, fuente TEXT NOT NULL, captura_hash TEXT, datos TEXT DEFAULT '{}',
  relevancia REAL DEFAULT 0, hash_dedupe TEXT UNIQUE, revisado INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS ix_ev_ts ON eventos(ts);
CREATE INDEX IF NOT EXISTS ix_ev_ent ON eventos(entidad_id, ts);
CREATE TABLE IF NOT EXISTS snapshots(
  url TEXT NOT NULL, ts TEXT NOT NULL, hash TEXT NOT NULL, texto TEXT NOT NULL,
  PRIMARY KEY(url, ts));
CREATE TABLE IF NOT EXISTS hipotesis(
  id TEXT PRIMARY KEY, pregunta TEXT NOT NULL, alternativas TEXT NOT NULL,
  conclusion TEXT, probabilidad REAL, estado TEXT DEFAULT 'abierta',
  creado TEXT NOT NULL, actualizado TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS predicciones(
  id TEXT PRIMARY KEY, enunciado TEXT NOT NULL, criterio TEXT NOT NULL,
  probabilidad REAL NOT NULL, fecha_limite TEXT NOT NULL, entidad_id TEXT,
  hipotesis_id TEXT, estado TEXT DEFAULT 'abierta', resuelta_en TEXT,
  evidencia_resolucion TEXT, resuelta_por TEXT, creado TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS perfiles(
  entidad_id TEXT PRIMARY KEY, doctrina TEXT NOT NULL, actualizado TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wargames(
  id TEXT PRIMARY KEY, escenario TEXT NOT NULL, movimientos TEXT NOT NULL,
  conclusion TEXT, creado TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS boletines(
  id TEXT PRIMARY KEY, tipo TEXT NOT NULL, lista TEXT NOT NULL, payload TEXT NOT NULL,
  asunto TEXT NOT NULL, html TEXT NOT NULL, texto TEXT NOT NULL,
  estado TEXT DEFAULT 'borrador', verificacion TEXT, creado TEXT NOT NULL,
  enviado_en TEXT, envio TEXT);
CREATE TABLE IF NOT EXISTS bajas(
  email_hash TEXT NOT NULL, lista TEXT NOT NULL, ts TEXT NOT NULL,
  PRIMARY KEY(email_hash, lista));
CREATE TABLE IF NOT EXISTS envios(
  boletin_id TEXT NOT NULL, destinatario_hash TEXT NOT NULL, ts TEXT NOT NULL,
  estado TEXT NOT NULL, error TEXT, PRIMARY KEY(boletin_id, destinatario_hash));
"""

# Pesos de relevancia (se pueden sobreescribir en vigilancia.yaml → relevancia).
PESO_CAPA = {
    "corporativo": 1.0, "publico": 0.9, "web": 0.8, "talento": 0.7, "innovacion": 0.8,
    "medios": 0.6, "mercado": 0.7, "voz": 0.5, "publicidad": 0.6, "interno": 1.0,
    "regulacion": 0.9,
}
PESO_TIPO = {
    "fusion_adquisicion": 1.0, "ampliacion_capital": 0.9, "adjudicacion": 0.9,
    "cambio_precio": 0.85, "producto_nuevo": 0.9, "producto_retirado": 0.7,
    "cambio_mensaje": 0.6, "cambio_directivo": 0.8, "concurso_acreedores": 1.0,
    "patente": 0.6, "marca": 0.6, "contratacion_masiva": 0.8, "oferta_empleo": 0.3,
    "resena_patron": 0.6, "noticia": 0.4, "campana_ads": 0.5, "url_nueva": 0.3,
    "licitacion": 0.6, "subvencion": 0.6, "norma": 0.8, "release": 0.5, "otro": 0.3,
}
PESO_NIVEL = {
    "competidor_directo": 1.0, "entrante": 0.9, "competidor_indirecto": 0.7,
    "cliente": 0.8, "proveedor": 0.6, "regulador": 0.8, "mercado": 0.6, "propia": 1.0,
}

# Escala de lenguaje estimativo (inspirada en ICD 203).
ESCALA = [
    (0.05, "casi imposible"), (0.20, "muy improbable"), (0.45, "improbable"),
    (0.55, "tan probable como no"), (0.80, "probable"), (0.95, "muy probable"),
    (1.01, "casi seguro"),
]

_locks: dict[str, threading.Lock] = {}


def ahora() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def expresion(p: float) -> str:
    if not 0 <= p <= 1:
        raise ValueError("probabilidad fuera de [0, 1]")
    for tope, texto in ESCALA:
        if p < tope:
            return texto
    return ESCALA[-1][1]


class Grafo:
    def __init__(self, cwp_ctx: dict[str, Any] | None) -> None:
        path = tenant_dir(cwp_ctx) / "grafo.db"
        self.key = str(path)
        _locks.setdefault(self.key, threading.Lock())
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    # --- utilidades --------------------------------------------------------
    def _nuevo_id(self, tabla: str, prefijo: str) -> str:
        n = self.db.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0] + 1
        while True:
            cand = f"{prefijo}-{n:05d}"
            if not self.db.execute(f"SELECT 1 FROM {tabla} WHERE id=?", (cand,)).fetchone():
                return cand
            n += 1

    @staticmethod
    def fila(r: sqlite3.Row | None) -> dict[str, Any] | None:
        if r is None:
            return None
        d = dict(r)
        for k in ("alias", "ids", "datos", "alternativas", "doctrina", "movimientos",
                  "payload", "verificacion", "envio"):
            if k in d and isinstance(d[k], str):
                try:
                    d[k] = json.loads(d[k])
                except json.JSONDecodeError:
                    pass
        return d

    # --- entidades ---------------------------------------------------------
    def entidad_alta(self, tipo: str, nombre: str, nivel: str = "competidor_directo",
                     alias: list[str] | None = None, ids: dict | None = None,
                     sector: str | None = None) -> dict:
        existente = self.entidad_buscar(nombre, limite=1, exacta=True)
        if existente:
            return existente[0]
        with _locks[self.key]:
            eid = self._nuevo_id("entidades", "E")
            self.db.execute(
                "INSERT INTO entidades VALUES(?,?,?,?,?,?,?,?)",
                (eid, tipo, nombre, json.dumps(alias or [], ensure_ascii=False),
                 json.dumps(ids or {}, ensure_ascii=False), nivel, sector, ahora()))
            self.db.commit()
        return self.entidad(eid)

    def entidad(self, eid: str) -> dict | None:
        return self.fila(self.db.execute("SELECT * FROM entidades WHERE id=?", (eid,)).fetchone())

    def entidad_buscar(self, texto: str, limite: int = 10, exacta: bool = False) -> list[dict]:
        t = texto.strip().lower()
        out = []
        for r in self.db.execute("SELECT * FROM entidades"):
            d = self.fila(r)
            nombres = [d["nombre"].lower()] + [a.lower() for a in d["alias"]]
            vals = [str(v).lower() for v in d["ids"].values()]
            if exacta:
                hit = t in nombres or t in vals
            else:
                hit = any(t in n for n in nombres) or t in vals
            if hit:
                out.append(d)
            if len(out) >= limite:
                break
        return out

    def relacion_alta(self, origen: str, destino: str, tipo: str, desde: str | None = None,
                      evento_id: str | None = None) -> dict:
        for e in (origen, destino):
            if not self.entidad(e):
                raise ValueError(f"entidad {e} no existe")
        self.db.execute(
            "INSERT OR IGNORE INTO relaciones(origen,destino,tipo,desde,evento_id) VALUES(?,?,?,?,?)",
            (origen, destino, tipo, desde, evento_id))
        self.db.commit()
        return {"origen": origen, "destino": destino, "tipo": tipo, "desde": desde}

    def relaciones(self, eid: str) -> list[dict]:
        q = "SELECT * FROM relaciones WHERE origen=? OR destino=?"
        return [dict(r) for r in self.db.execute(q, (eid, eid))]

    # --- eventos -----------------------------------------------------------
    def relevancia(self, capa: str, tipo: str, entidad_id: str | None,
                   pesos: dict | None = None) -> float:
        pesos = pesos or {}
        pc = {**PESO_CAPA, **pesos.get("capa", {})}.get(capa, 0.5)
        pt = {**PESO_TIPO, **pesos.get("tipo", {})}.get(tipo, 0.3)
        nivel = (self.entidad(entidad_id) or {}).get("nivel") if entidad_id else "mercado"
        pn = {**PESO_NIVEL, **pesos.get("nivel", {})}.get(nivel or "mercado", 0.5)
        return round(pc * pt * pn, 3)

    def evento_registrar(self, capa: str, tipo: str, titulo: str, fuente: str,
                         ts: str | None = None, entidad_id: str | None = None,
                         resumen: str | None = None, url: str | None = None,
                         captura_hash: str | None = None, datos: dict | None = None,
                         clave_dedupe: str | None = None, pesos: dict | None = None) -> dict:
        from .http import sha256

        if entidad_id and not self.entidad(entidad_id):
            raise ValueError(f"entidad {entidad_id} no existe")
        dedupe = sha256(clave_dedupe or f"{capa}|{tipo}|{entidad_id}|{url}|{titulo}")
        prev = self.db.execute("SELECT * FROM eventos WHERE hash_dedupe=?", (dedupe,)).fetchone()
        if prev:
            d = self.fila(prev)
            d["duplicado"] = True
            return d
        with _locks[self.key]:
            evid = self._nuevo_id("eventos", "EV")
            rel = self.relevancia(capa, tipo, entidad_id, pesos)
            self.db.execute(
                "INSERT INTO eventos(id,ts,detectado,entidad_id,capa,tipo,titulo,resumen,url,"
                "fuente,captura_hash,datos,relevancia,hash_dedupe) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (evid, ts or ahora(), ahora(), entidad_id, capa, tipo, titulo[:300], resumen,
                 url, fuente, captura_hash, json.dumps(datos or {}, ensure_ascii=False), rel, dedupe))
            self.db.commit()
        d = self.evento(evid)
        d["duplicado"] = False
        return d

    def evento(self, evid: str) -> dict | None:
        return self.fila(self.db.execute("SELECT * FROM eventos WHERE id=?", (evid,)).fetchone())

    def eventos(self, desde: str | None = None, hasta: str | None = None,
                entidad_id: str | None = None, capa: str | None = None,
                min_relevancia: float = 0.0, limite: int = 200) -> list[dict]:
        q, a = "SELECT * FROM eventos WHERE relevancia>=?", [min_relevancia]
        if desde:
            q += " AND ts>=?"; a.append(desde)
        if hasta:
            q += " AND ts<=?"; a.append(hasta)
        if entidad_id:
            q += " AND entidad_id=?"; a.append(entidad_id)
        if capa:
            q += " AND capa=?"; a.append(capa)
        q += " ORDER BY relevancia DESC, ts DESC LIMIT ?"; a.append(min(limite, 1000))
        return [self.fila(r) for r in self.db.execute(q, a)]

    # --- snapshots (diffs web) --------------------------------------------
    def snapshot_ultimo(self, url: str) -> dict | None:
        r = self.db.execute("SELECT * FROM snapshots WHERE url=? ORDER BY ts DESC LIMIT 1",
                            (url,)).fetchone()
        return dict(r) if r else None

    def snapshot_guardar(self, url: str, h: str, texto: str) -> None:
        self.db.execute("INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?)", (url, ahora(), h, texto))
        self.db.commit()

    # --- hipótesis (ACH) ---------------------------------------------------
    def hipotesis_registrar(self, pregunta: str, alternativas: list[dict],
                            hid: str | None = None) -> dict:
        if len(alternativas) < 2:
            raise ValueError("ACH exige al menos dos hipótesis alternativas")
        todas = {e for alt in alternativas
                 for e in alt.get("a_favor", []) + alt.get("en_contra", [])}
        faltan = [e for e in todas if not self.evento(e)]
        if faltan:
            raise ValueError(f"evidencias inexistentes: {faltan}")
        # Puntuación ACH determinista: gana la que menos evidencia en contra tiene.
        for alt in alternativas:
            alt["inconsistencias"] = len(alt.get("en_contra", []))
            alt["consistencias"] = len(alt.get("a_favor", []))
        ordenadas = sorted(alternativas, key=lambda x: (x["inconsistencias"], -x["consistencias"]))
        conclusion = ordenadas[0].get("texto")
        with _locks[self.key]:
            hid = hid or self._nuevo_id("hipotesis", "H")
            existe = self.db.execute("SELECT creado FROM hipotesis WHERE id=?", (hid,)).fetchone()
            creado = existe[0] if existe else ahora()
            self.db.execute(
                "INSERT OR REPLACE INTO hipotesis(id,pregunta,alternativas,conclusion,estado,creado,actualizado)"
                " VALUES(?,?,?,?,?,?,?)",
                (hid, pregunta, json.dumps(alternativas, ensure_ascii=False), conclusion,
                 "abierta", creado, ahora()))
            self.db.commit()
        return self.fila(self.db.execute("SELECT * FROM hipotesis WHERE id=?", (hid,)).fetchone())

    def hipotesis(self, estado: str | None = None) -> list[dict]:
        q, a = "SELECT * FROM hipotesis", []
        if estado:
            q += " WHERE estado=?"; a.append(estado)
        return [self.fila(r) for r in self.db.execute(q + " ORDER BY actualizado DESC", a)]

    # --- predicciones y calibración ---------------------------------------
    def prediccion_registrar(self, enunciado: str, criterio: str, probabilidad: float,
                             fecha_limite: str, entidad_id: str | None = None,
                             hipotesis_id: str | None = None) -> dict:
        expresion(probabilidad)
        datetime.fromisoformat(fecha_limite)
        if len(criterio) < 20:
            raise ValueError("el criterio de resolución debe ser verificable y explícito")
        with _locks[self.key]:
            pid = self._nuevo_id("predicciones", "P")
            self.db.execute(
                "INSERT INTO predicciones(id,enunciado,criterio,probabilidad,fecha_limite,entidad_id,"
                "hipotesis_id,creado) VALUES(?,?,?,?,?,?,?,?)",
                (pid, enunciado, criterio, probabilidad, fecha_limite, entidad_id, hipotesis_id, ahora()))
            self.db.commit()
        return self.prediccion(pid)

    def prediccion(self, pid: str) -> dict | None:
        d = self.fila(self.db.execute("SELECT * FROM predicciones WHERE id=?", (pid,)).fetchone())
        if d:
            d["expresion"] = expresion(d["probabilidad"])
        return d

    def predicciones(self, estado: str | None = None) -> list[dict]:
        q, a = "SELECT id FROM predicciones", []
        if estado:
            q += " WHERE estado=?"; a.append(estado)
        return [self.prediccion(r[0]) for r in self.db.execute(q + " ORDER BY fecha_limite", a)]

    def prediccion_resolver(self, pid: str, cumplida: bool | None, evidencia_evento: str | None,
                            por: str) -> dict:
        p = self.prediccion(pid)
        if not p:
            raise ValueError("predicción inexistente")
        if p["estado"] != "abierta":
            raise ValueError("la predicción ya está resuelta")
        if cumplida is not None and not (evidencia_evento and self.evento(evidencia_evento)):
            raise ValueError("resolver exige un evento de evidencia existente")
        estado = "anulada" if cumplida is None else ("cumplida" if cumplida else "fallida")
        self.db.execute(
            "UPDATE predicciones SET estado=?, resuelta_en=?, evidencia_resolucion=?, resuelta_por=? WHERE id=?",
            (estado, ahora(), evidencia_evento, por, pid))
        self.db.commit()
        return self.prediccion(pid)

    def track_record(self) -> dict:
        res = [p for p in self.predicciones() if p["estado"] in ("cumplida", "fallida")]
        if not res:
            return {"resueltas": 0, "brier": None, "calibracion": [], "abiertas":
                    len(self.predicciones("abierta"))}
        brier = sum((p["probabilidad"] - (p["estado"] == "cumplida")) ** 2 for p in res) / len(res)
        cubos = []
        for lo in [i / 10 for i in range(10)]:
            g = [p for p in res if lo <= p["probabilidad"] < lo + 0.1 or (lo == 0.9 and p["probabilidad"] == 1)]
            if g:
                cubos.append({
                    "rango": f"{int(lo*100)}–{int(lo*100)+10} %", "n": len(g),
                    "prob_media": round(sum(p["probabilidad"] for p in g) / len(g), 3),
                    "frecuencia_real": round(sum(p["estado"] == "cumplida" for p in g) / len(g), 3)})
        return {"resueltas": len(res), "brier": round(brier, 4),
                "aciertos": sum(p["estado"] == "cumplida" for p in res),
                "abiertas": len(self.predicciones("abierta")), "calibracion": cubos}

    # --- perfiles y wargames ----------------------------------------------
    def perfil_guardar(self, entidad_id: str, doctrina: dict) -> dict:
        if not self.entidad(entidad_id):
            raise ValueError("entidad inexistente")
        evs = doctrina.get("evidencias", [])
        faltan = [e for e in evs if not self.evento(e)]
        if faltan:
            raise ValueError(f"evidencias inexistentes: {faltan}")
        self.db.execute("INSERT OR REPLACE INTO perfiles VALUES(?,?,?)",
                        (entidad_id, json.dumps(doctrina, ensure_ascii=False), ahora()))
        self.db.commit()
        return self.perfil(entidad_id)

    def perfil(self, entidad_id: str) -> dict | None:
        return self.fila(self.db.execute("SELECT * FROM perfiles WHERE entidad_id=?",
                                         (entidad_id,)).fetchone())

    def wargame_registrar(self, escenario: str, movimientos: list[dict], conclusion: str) -> dict:
        with _locks[self.key]:
            wid = self._nuevo_id("wargames", "W")
            self.db.execute("INSERT INTO wargames VALUES(?,?,?,?,?)",
                            (wid, escenario, json.dumps(movimientos, ensure_ascii=False),
                             conclusion, ahora()))
            self.db.commit()
        return self.fila(self.db.execute("SELECT * FROM wargames WHERE id=?", (wid,)).fetchone())
