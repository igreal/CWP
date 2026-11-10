"""Piezas, credenciales, trabajos en segundo plano y colas de publicación de Subacuático.

Todos los conectores de Subacuático comparten el volumen ``SUBACUATICO_DIR`` (por defecto
``/data/subacuatico``, en el host ``datos/subacuatico``):

    piezas/<SUB-AAAA-nnnn>/      carpeta de cada pieza: articulo.html, portada.jpg, video-youtube.mp4…
    credenciales/*.json          tokens de Instagram y TikTok (los crean sus scripts de autorización)
    afiliados/                   programas.yaml, afiliados.db e informes de las redes
    trabajos/<id>.json           trabajos largos (vídeo, Veo, subidas) para consultar su estado
    colas/<red>.db               publicaciones programadas (Instagram, TikTok)
    marca/                       logo.png y fuentes de la marca (opcional)
    musica/                      pistas con licencia para los vídeos (opcional)

Modo de publicación (``SUBACUATICO_MODO_PUBLICACION``):
    privado  (por defecto) nada se hace público: WordPress en borrador, YouTube privado,
             Instagram retenido en cola, TikTok solo para mí (SELF_ONLY).
    publico  se programa de verdad en las fechas indicadas.
Es un guardarraíl independiente del modelo: lo cambia una persona en el .env.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import time
import traceback
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Código de pieza del backlog: <PREFIJO>-AAAA-nnnn. El prefijo es el del departamento en MCP-CONTENIDOS
# (SUB en buceo, PYM en pymes…) y es único por empresa, así que las carpetas no chocan.
PIEZA_RE = re.compile(r"^[A-Z]{2,5}-\d{4}-\d{4}$")
_NOMBRE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def base_dir() -> Path:
    return Path(os.getenv("SUBACUATICO_DIR", "/data/subacuatico"))


def modo_publicacion() -> str:
    m = os.getenv("SUBACUATICO_MODO_PUBLICACION", "privado").strip().lower()
    return "publico" if m in ("publico", "público", "public") else "privado"


def es_publico() -> bool:
    return modo_publicacion() == "publico"


def ahora_utc() -> datetime:
    return datetime.now(UTC)


def parse_fecha(valor: str) -> datetime:
    """ISO 8601 con zona («2026-10-20T19:30:00+02:00»). Sin zona se entiende Europe/Madrid."""
    from zoneinfo import ZoneInfo

    raw = (valor or "").strip().replace(" ", "T")
    if not raw:
        raise ValueError("Falta la fecha (ISO 8601, p. ej. 2026-10-20T19:30:00+02:00).")
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(os.getenv("TZ", "Europe/Madrid") or "Europe/Madrid"))
    return dt.astimezone(UTC)


# ─────────────────────────── carpeta de pieza ───────────────────────────


def validar_pieza(pieza: str) -> str:
    p = (pieza or "").strip().upper()
    if not PIEZA_RE.match(p):
        raise ValueError(f"Identificador de pieza no válido «{pieza}»: formato <PREFIJO>-AAAA-nnnn (código de la pieza en el backlog).")
    return p


def carpeta_pieza(pieza: str, crear: bool = True) -> Path:
    d = base_dir() / "piezas" / validar_pieza(pieza)
    if crear:
        d.mkdir(parents=True, exist_ok=True)
    return d


def ruta_en_pieza(pieza: str, nombre: str, debe_existir: bool = False) -> Path:
    """Fichero dentro de la carpeta de la pieza (sin rutas relativas ni subcarpetas)."""
    nombre = (nombre or "").strip()
    if not _NOMBRE_RE.match(nombre) or ".." in nombre:
        raise ValueError(f"Nombre de fichero no válido «{nombre}» (solo letras, números, punto, guion y guion bajo).")
    p = carpeta_pieza(pieza) / nombre
    if debe_existir and not p.exists():
        disponibles = ", ".join(sorted(x.name for x in p.parent.iterdir())) or "ninguno"
        raise FileNotFoundError(f"No existe {nombre} en la pieza {pieza}. Ficheros: {disponibles}")
    return p


def resolver_fichero(pieza: str, ref: str) -> Path:
    """«portada.jpg» (en la carpeta de la pieza) o «marca/logo.png» / «musica/x.mp3» (comunes)."""
    ref = (ref or "").strip()
    if "/" in ref:
        rel = Path(ref)
        if rel.is_absolute() or ".." in rel.parts or rel.parts[0] not in ("marca", "musica", "piezas"):
            raise ValueError(f"Ruta no permitida «{ref}»: usa un fichero de la pieza o marca/…, musica/…")
        p = base_dir() / rel
        if not p.exists():
            raise FileNotFoundError(f"No existe {ref}")
        return p
    return ruta_en_pieza(pieza, ref, debe_existir=True)


def metadatos(pieza: str) -> dict[str, Any]:
    p = carpeta_pieza(pieza) / "metadatos.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


_meta_lock = threading.Lock()


def actualizar_metadatos(pieza: str, cambios: dict[str, Any]) -> dict[str, Any]:
    """Mezcla ``cambios`` en metadatos.json (los dict se mezclan un nivel; el resto se sustituye)."""
    with _meta_lock:
        meta = metadatos(pieza)
        for k, v in cambios.items():
            if isinstance(v, dict) and isinstance(meta.get(k), dict):
                meta[k] = {**meta[k], **v}
            else:
                meta[k] = v
        meta["actualizado"] = ahora_utc().isoformat()
        (carpeta_pieza(pieza) / "metadatos.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return meta


def registrar_publicacion(pieza: str, canal: str, datos: dict[str, Any]) -> None:
    if not pieza:
        return
    try:
        actualizar_metadatos(pieza, {"publicaciones": {canal: {**datos, "en": ahora_utc().isoformat()}}})
    except ValueError:
        pass


# ─────────────────────────── divulgación (publicidad, afiliación, IA) ───────────────────────────

MARCAS_AFILIACION = re.compile(
    r"(enlaces? de afiliad|afiliad[oa]s?\b|#afiliad|comisi[oó]n|#ad\b|#publicidad|publicidad|patrocinad|"
    r"colaboraci[oó]n pagada|promoci[oó]n pagada)", re.IGNORECASE)
MARCAS_IA = re.compile(r"(generad[oa]s? (con|por) (la )?(ia|inteligencia artificial)|#ia\b|#aigenerated|contenido sint[eé]tico|"
                       r"im[aá]gen(es)? (de|con) ia|v[ií]deo (de|con) ia|creado con ia)", re.IGNORECASE)


def comprobar_divulgacion(texto: str, *, afiliacion: bool, patrocinio: bool, ia: bool) -> list[str]:
    """Faltas de divulgación en un texto público (pie de foto, título, descripción)."""
    faltas = []
    t = texto or ""
    if (afiliacion or patrocinio) and not MARCAS_AFILIACION.search(t):
        faltas.append("falta la divulgación de afiliación/publicidad (p. ej. «Contiene enlaces de afiliado» o «#publicidad»)")
    if ia and not MARCAS_IA.search(t):
        faltas.append("falta indicar el contenido generado con IA (p. ej. «Imágenes generadas con IA»)")
    return faltas


def flags_pieza(pieza: str) -> dict[str, bool]:
    m = metadatos(pieza) if pieza else {}
    return {"afiliacion": bool(m.get("afiliacion")), "patrocinio": bool(m.get("patrocinio")), "ia": bool(m.get("ia"))}


# ─────────────────────────── credenciales ───────────────────────────


def cred_path(nombre: str) -> Path:
    return base_dir() / "credenciales" / f"{nombre}.json"


def _cred_ctx(nombre: str) -> dict[str, Any]:
    """Credencial inyectada por CWP (cwp_ctx.redes.<nombre>): cuenta del departamento o de empresa."""
    try:
        from shared import tenant_ctx

        redes = tenant_ctx.section("redes") or {}
        cred = redes.get(nombre)
        if isinstance(cred, dict) and cred.get("access_token"):
            out = dict(cred)
            out["_desde_ctx"] = True
            return out
    except Exception:  # noqa: BLE001
        pass
    return {}


def cargar_cred(nombre: str) -> dict[str, Any]:
    cred = _cred_ctx(nombre)
    if cred:
        return cred
    p = cred_path(nombre)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def guardar_cred(nombre: str, datos: dict[str, Any]) -> None:
    if datos.pop("_desde_ctx", None):
        return  # la credencial vive en la consola (BD cifrada); CWP la renueva y la reinyecta
    p = cred_path(nombre)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


# ─────────────────────────── trabajos largos ───────────────────────────
# Las llamadas MCP de CWP esperan como mucho ~120 s: lo largo (montaje de vídeo, Veo, subidas)
# corre en segundo plano y se consulta con <prefijo>_trabajo(id, esperar_segundos).

_executor = ThreadPoolExecutor(max_workers=int(os.getenv("SUBACUATICO_TRABAJOS", "2")), thread_name_prefix="sub-trabajo")


def _trabajo_path(tid: str) -> Path:
    if not re.match(r"^[a-z]+-[0-9a-f]{12}$", tid or ""):
        raise ValueError(f"Identificador de trabajo no válido «{tid}»")
    return base_dir() / "trabajos" / f"{tid}.json"


def _guardar_trabajo(t: dict[str, Any]) -> None:
    p = _trabajo_path(t["id"])
    p.parent.mkdir(parents=True, exist_ok=True)
    t["actualizado"] = ahora_utc().isoformat()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(t, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    tmp.replace(p)


def leer_trabajo(tid: str) -> dict[str, Any]:
    p = _trabajo_path(tid)
    if not p.exists():
        raise FileNotFoundError(f"No existe el trabajo {tid}")
    return json.loads(p.read_text(encoding="utf-8"))


def lanzar_trabajo(tipo: str, descripcion: str, fn: Callable[[Callable[[str], None]], dict[str, Any]],
                   pieza: str = "", sincrono: bool = False) -> dict[str, Any]:
    """Ejecuta ``fn(progreso)`` en segundo plano. ``fn`` devuelve el resultado (dict)."""
    t = {"id": f"{tipo}-{uuid.uuid4().hex[:12]}", "tipo": tipo, "descripcion": descripcion, "pieza": pieza,
         "estado": "en_curso", "progreso": "en cola", "creado": ahora_utc().isoformat(), "resultado": None, "error": None}
    _guardar_trabajo(t)

    def progreso(msg: str) -> None:
        t["progreso"] = msg
        _guardar_trabajo(t)

    def run() -> None:
        try:
            t["resultado"] = fn(progreso)
            t["estado"] = "terminado"
            t["progreso"] = "terminado"
        except Exception as exc:  # noqa: BLE001
            t["estado"] = "error"
            t["error"] = str(exc)[:1500]
            t["traza"] = traceback.format_exc()[-2000:]
        _guardar_trabajo(t)

    if sincrono:
        run()
    else:
        _executor.submit(run)
    return {k: v for k, v in t.items() if k != "traza"}


def esperar_trabajo(tid: str, esperar_segundos: int = 0) -> dict[str, Any]:
    limite = time.time() + max(0, min(int(esperar_segundos or 0), 100))
    while True:
        t = leer_trabajo(tid)
        if t["estado"] != "en_curso" or time.time() >= limite:
            t.pop("traza", None)
            return t
        time.sleep(3)


# ─────────────────────────── colas de publicación programada ───────────────────────────


class Cola:
    """Publicaciones programadas de una red (Instagram, TikTok) en SQLite + hilo que las ejecuta."""

    ESTADOS = ("programada", "retenida_modo_privado", "publicando", "publicada", "error", "cancelada")

    def __init__(self, red: str, ejecutor: Callable[[dict[str, Any]], dict[str, Any]], intervalo: int = 30):
        self.red = red
        self.ejecutor = ejecutor
        self.intervalo = intervalo
        self._lock = threading.Lock()
        self._hilo: threading.Thread | None = None

    def _db(self) -> sqlite3.Connection:
        p = base_dir() / "colas" / f"{self.red}.db"
        p.parent.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(p, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("""CREATE TABLE IF NOT EXISTS cola (
            id TEXT PRIMARY KEY, pieza TEXT, publicar_en TEXT NOT NULL, estado TEXT NOT NULL,
            datos TEXT NOT NULL, resultado TEXT, error TEXT, intentos INTEGER DEFAULT 0,
            creada TEXT NOT NULL, actualizada TEXT NOT NULL)""")
        return c

    @staticmethod
    def _fila(r: sqlite3.Row) -> dict[str, Any]:
        d = dict(r)
        d["datos"] = json.loads(d["datos"])
        d["resultado"] = json.loads(d["resultado"]) if d.get("resultado") else None
        return d

    def programar(self, pieza: str, publicar_en: datetime, datos: dict[str, Any]) -> dict[str, Any]:
        estado = "programada" if es_publico() else "retenida_modo_privado"
        cid = f"{self.red[:2]}-{uuid.uuid4().hex[:10]}"
        now = ahora_utc().isoformat()
        with self._lock, self._db() as c:
            c.execute("INSERT INTO cola VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (cid, pieza, publicar_en.isoformat(), estado, _json(datos), None, None, 0, now, now))
        return {"id": cid, "estado": estado, "publicar_en": publicar_en.isoformat(), "modo": modo_publicacion()}

    def listar(self, estado: str = "", pieza: str = "", limite: int = 50) -> list[dict[str, Any]]:
        q, args = "SELECT * FROM cola WHERE 1=1", []
        if estado:
            q += " AND estado=?"
            args.append(estado)
        if pieza:
            q += " AND pieza=?"
            args.append(pieza)
        q += " ORDER BY publicar_en DESC LIMIT ?"
        args.append(max(1, min(int(limite or 50), 200)))
        with self._db() as c:
            return [self._fila(r) for r in c.execute(q, args).fetchall()]

    def obtener(self, cid: str) -> dict[str, Any]:
        with self._db() as c:
            r = c.execute("SELECT * FROM cola WHERE id=?", (cid,)).fetchone()
        if r is None:
            raise ValueError(f"No existe la publicación {cid} en la cola de {self.red}")
        return self._fila(r)

    def cambiar(self, cid: str, **campos: Any) -> None:
        campos["actualizada"] = ahora_utc().isoformat()
        for k in ("resultado", "datos"):
            if k in campos and not isinstance(campos[k], (str, type(None))):
                campos[k] = _json(campos[k])
        sets = ", ".join(f"{k}=?" for k in campos)
        with self._lock, self._db() as c:
            c.execute(f"UPDATE cola SET {sets} WHERE id=?", (*campos.values(), cid))

    def cancelar(self, cid: str) -> dict[str, Any]:
        f = self.obtener(cid)
        if f["estado"] not in ("programada", "retenida_modo_privado", "error"):
            raise ValueError(f"No se puede cancelar: está {f['estado']}")
        self.cambiar(cid, estado="cancelada")
        return self.obtener(cid)

    def reprogramar(self, cid: str, publicar_en: datetime) -> dict[str, Any]:
        """Nueva fecha. Las retenidas en modo privado no se liberan solas al pasar a público:
        hay que reprogramarlas (decisión explícita)."""
        f = self.obtener(cid)
        if f["estado"] in ("publicando", "publicada", "cancelada"):
            raise ValueError(f"No se puede reprogramar: está {f['estado']}")
        estado = "programada" if es_publico() else "retenida_modo_privado"
        self.cambiar(cid, estado=estado, publicar_en=publicar_en.isoformat(), error=None, intentos=0)
        return self.obtener(cid)

    def vencidas(self) -> list[dict[str, Any]]:
        now = ahora_utc().isoformat()
        with self._db() as c:
            rows = c.execute("SELECT * FROM cola WHERE estado='programada' AND publicar_en<=? ORDER BY publicar_en", (now,)).fetchall()
        return [self._fila(r) for r in rows]

    def procesar(self) -> list[dict[str, Any]]:
        hechos = []
        if not es_publico():
            return hechos
        for f in self.vencidas():
            self.cambiar(f["id"], estado="publicando", intentos=f["intentos"] + 1)
            try:
                res = self.ejecutor(f)
                self.cambiar(f["id"], estado="publicada", resultado=res, error=None)
                registrar_publicacion(f.get("pieza") or "", self.red, res)
                hechos.append({"id": f["id"], "ok": True, **res})
            except Exception as exc:  # noqa: BLE001
                estado = "programada" if f["intentos"] + 1 < 3 else "error"
                self.cambiar(f["id"], estado=estado, error=str(exc)[:1000])
                hechos.append({"id": f["id"], "ok": False, "error": str(exc)})
        return hechos

    def arrancar(self) -> None:
        if self._hilo is not None or os.getenv("SUBACUATICO_SIN_COLA") == "1":
            return

        def bucle() -> None:
            while True:
                try:
                    self.procesar()
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
                time.sleep(self.intervalo)

        self._hilo = threading.Thread(target=bucle, name=f"cola-{self.red}", daemon=True)
        self._hilo.start()


def error_payload(exc: Exception) -> dict[str, Any]:
    import httpx

    if isinstance(exc, httpx.HTTPStatusError):
        r = exc.response
        try:
            detalle = r.json()
        except Exception:  # noqa: BLE001
            detalle = r.text[:400]
        return {"ok": False, "error": f"{r.request.method} {r.request.url.host} respondió {r.status_code}", "detalle": detalle}
    if isinstance(exc, (ValueError, FileNotFoundError, PermissionError, RuntimeError)):
        return {"ok": False, "error": str(exc)}
    return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
