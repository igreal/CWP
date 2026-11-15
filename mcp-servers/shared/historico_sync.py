"""Lanzador común de las sincronizaciones del histórico de publicación (``*_sincronizar_historico``).

Cada MCP de plataforma aporta una función ``recorrer(escritor, progreso, desde)`` que pide los datos
a la API (paginando) y los entrega al ``Escritor``, que los guarda por lotes en la BD de contenidos
de la empresa, aislados por departamento. La descarga corre en segundo plano (las llamadas MCP de
CWP esperan ~120 s) y se consulta con ``*_trabajo`` / ``historico_estado``.
"""
from __future__ import annotations

import contextvars
import json
import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any

from shared import historico as H
from shared import subacuatico as S
from shared import tenant_ctx

_EN_CURSO: set[tuple[str, str, str]] = set()
_ABREV = {"wordpress": "wp", "instagram": "ig", "tiktok": "tt", "youtube": "yt"}
_LOCK = threading.Lock()


class Escritor:
    """Acumula filas y las escribe en lotes (transacciones cortas)."""

    def __init__(self, tenant: str, vertical: str, plataforma: str, lote: int = 50):
        self.tenant, self.vertical, self.plataforma, self.lote = tenant, vertical, plataforma, lote
        self._pubs: list[dict[str, Any]] = []
        self._coms: list[dict[str, Any]] = []
        self.totales = {"publicaciones": 0, "publicaciones_nuevas": 0, "comentarios": 0, "comentarios_nuevos": 0}

    def publicacion(self, pub: dict[str, Any]) -> None:
        self._pubs.append(pub)
        if len(self._pubs) >= self.lote:
            self.volcar()

    def comentario(self, com: dict[str, Any]) -> None:
        self._coms.append(com)
        if len(self._coms) >= self.lote * 4:
            self.volcar()

    def volcar(self) -> None:
        if not self._pubs and not self._coms:
            return
        with H.conexion(self.tenant) as db:
            for p in self._pubs:
                nueva = H.guardar_publicacion(db, self.vertical, self.plataforma, p)
                self.totales["publicaciones"] += 1
                self.totales["publicaciones_nuevas"] += int(nueva)
            for c in self._coms:
                nuevo = H.guardar_comentario(db, self.vertical, self.plataforma, c)
                self.totales["comentarios"] += 1
                self.totales["comentarios_nuevos"] += int(nuevo)
        self._pubs, self._coms = [], []

    def ejecutar(self, fn: Callable[[Any], Any]) -> Any:
        """Ejecuta ``fn(db)`` en una transacción propia (marcar respondidos, etc.)."""
        self.volcar()
        with H.conexion(self.tenant) as db:
            return fn(db)


def contexto() -> tuple[str, str]:
    tenant = tenant_ctx.tenant_slug()
    dept = tenant_ctx.department_id()
    if not tenant or not dept:
        raise RuntimeError("Esta tool necesita empresa y departamento en el contexto (la llama un agente de CWP).")
    return tenant, dept


def lanzar(plataforma: str, completo: bool,
           recorrer: Callable[[Escritor, Callable[[str], None], datetime | None], dict[str, Any] | None],
           *, autor_cuenta: Callable[[], str] | None = None, esperar_segundos: int = 0) -> dict[str, Any]:
    """Lanza la sincronización en segundo plano y devuelve el trabajo (id, estado, progreso)."""
    tenant, dept = contexto()
    clave = (tenant, dept, plataforma)
    with _LOCK:
        if clave in _EN_CURSO:
            with H.conexion(tenant) as db:
                st = H.estado_sync(db, dept, plataforma)
            return {"ok": True, "ya_en_curso": True, "trabajo": st.get("trabajo"), "sync": st}
        _EN_CURSO.add(clave)
    with H.conexion(tenant) as db:
        desde = None if completo else H.desde_incremental(db, dept, plataforma)
    completa = completo or desde is None  # la primera vez siempre es completa
    ctx = contextvars.copy_context()  # credenciales y departamento inyectados por CWP en esta llamada

    def trabajo(progreso: Callable[[str], None]) -> dict[str, Any]:
        esc = Escritor(tenant, dept, plataforma)
        try:
            extra = ctx.run(recorrer, esc, progreso, None if completa else desde) or {}
            esc.volcar()
            if autor_cuenta:
                cuenta = ctx.run(autor_cuenta) or ""
                esc.totales["comentarios_marcados_respondidos"] = esc.ejecutar(
                    lambda db: H.marcar_respondidos(db, dept, plataforma, cuenta))
            esc.totales["vinculo_piezas"] = esc.ejecutar(lambda db: H.vincular_piezas(db, dept, plataforma))
            esc.totales.update(extra)
            with H.conexion(tenant) as db:
                H.marcar_sync(db, dept, plataforma, estado="ok", completa=completa, totales=esc.totales)
            return {"plataforma": plataforma, "modo": "completa" if completa else "incremental",
                    "desde": desde.isoformat() if desde and not completa else None, **esc.totales}
        except Exception as exc:  # noqa: BLE001
            try:
                esc.volcar()  # lo descargado hasta el fallo se conserva
            except Exception:  # noqa: BLE001
                pass
            with H.conexion(tenant) as db:
                H.marcar_sync(db, dept, plataforma, estado="error", completa=completa, totales=esc.totales,
                              error=str(exc)[:1000])
            raise
        finally:
            with _LOCK:
                _EN_CURSO.discard(clave)

    with H.conexion(tenant) as db:  # antes de lanzar: el trabajo puede acabar antes de volver aquí
        H.marcar_sync(db, dept, plataforma, estado="en_curso", inicio=True)
    t = S.lanzar_trabajo(f"hist{_ABREV[plataforma]}", f"Histórico {plataforma} ({'completo' if completa else 'incremental'})",
                         trabajo)
    with H.conexion(tenant) as db:
        db.execute("UPDATE hist_sync SET trabajo=? WHERE vertical=? AND plataforma=?", (t["id"], dept, plataforma))
    if esperar_segundos:
        t = S.esperar_trabajo(t["id"], esperar_segundos)
    return {"ok": True, "modo": "completa" if completa else "incremental", "trabajo": t,
            "aviso": f"La descarga sigue en segundo plano: consulta el avance con historico_estado o con el id {t['id']}."}


def to_iso(valor: Any) -> str | None:
    """Fecha de la API (ISO, epoch o «AAAA-MM-DD HH:MM:SS») → ISO 8601 UTC."""
    if valor in (None, "", 0):
        return None
    try:
        if isinstance(valor, (int, float)) or (isinstance(valor, str) and valor.isdigit()):
            from datetime import UTC

            return datetime.fromtimestamp(int(valor), UTC).isoformat()
        s = str(valor).replace("Z", "+00:00")
        if " " in s and "T" not in s:
            s = s.replace(" ", "T")
        d = datetime.fromisoformat(s)
        if d.tzinfo is None:
            from datetime import UTC

            d = d.replace(tzinfo=UTC)
        return d.isoformat()
    except (ValueError, OSError):
        return str(valor)


def cola_local(cola: Any, escritor: Escritor, tipo: str = "") -> int:
    """Vuelca la cola local de CWP (programadas, retenidas, publicadas, error) como origen «cola_local».

    Las colas son de la instalación, no del departamento: solo entran las publicaciones cuya pieza
    pertenece al backlog de este departamento.
    """
    with H.conexion(escritor.tenant) as db:
        codigos = {r[0] for r in db.execute("SELECT codigo FROM piezas WHERE vertical=? AND codigo IS NOT NULL",
                                            (escritor.vertical,)).fetchall()}
        ids = {r[0] for r in db.execute("SELECT id FROM piezas WHERE vertical=?", (escritor.vertical,)).fetchall()}
    if not codigos and not ids:
        return 0
    with cola._db() as c:  # noqa: SLF001 — lectura completa (listar() limita a 200)
        filas = [cola._fila(r) for r in c.execute("SELECT * FROM cola ORDER BY publicar_en").fetchall()]  # noqa: SLF001
    n = 0
    for item in filas:
        if item.get("pieza") not in codigos and item.get("pieza") not in ids:
            continue
        datos = item.get("datos") or {}
        res = item.get("resultado") or {}
        texto = datos.get("texto") or datos.get("titulo") or ""
        marca = f"\n[{item['pieza']}]" if item.get("pieza") in codigos else ""  # el código vincula con la pieza
        escritor.publicacion({
            "id_externo": f"cola:{item['id']}", "origen": "cola_local", "tipo": datos.get("tipo") or tipo,
            "titulo": (datos.get("titulo") or texto)[:200], "texto": texto + marca,
            "url": res.get("permalink") or res.get("url") or res.get("share_url") or "",
            "estado": item.get("estado") or "", "programado_en": to_iso(item.get("publicar_en")),
            "publicado_en": to_iso(res.get("publicado_en") or (item.get("actualizada") if item.get("estado") == "publicada" else None)),
            "etiquetas": H.hashtags(texto),
            "datos": {"pieza": item.get("pieza"), "intentos": item.get("intentos"), "error": item.get("error"),
                      "resultado": res, "ficheros": datos.get("ficheros") or datos.get("fichero")},
        })
        n += 1
    return n


def dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)
