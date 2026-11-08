"""Almacén aislado por empresa y departamento para el flujo de contenidos."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PLATAFORMAS = ("instagram", "facebook", "tiktok", "telegram", "youtube", "wordpress")
ESTADOS_PIEZA = ("idea", "guion", "producida", "qa", "aprobada", "programada", "publicada", "medida", "descartada")
_LOCK = threading.RLock()
_DETENIDO = "publicacion_detenida"
_ESTADOS_CONSUMEN_CUOTA = ("preparada", "publicada", "error")


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _ahora() -> str:
    return datetime.now(UTC).isoformat()


def _ruta(tenant: str) -> Path:
    return Path(os.getenv("CONTENIDOS_DIR", "/data/contenidos")) / tenant / "contenidos.db"


def _crear_esquema(db: sqlite3.Connection) -> None:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS series (
            id TEXT PRIMARY KEY, vertical TEXT NOT NULL, nombre TEXT NOT NULL,
            descripcion TEXT NOT NULL DEFAULT '', cadencia TEXT NOT NULL DEFAULT '',
            activa INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE(id, vertical)
        );
        CREATE TABLE IF NOT EXISTS piezas (
            id TEXT PRIMARY KEY, vertical TEXT NOT NULL,
            serie_id TEXT, titulo TEXT NOT NULL, formato TEXT NOT NULL, estado TEXT NOT NULL,
            qa_ok INTEGER, etiqueta_ia INTEGER NOT NULL DEFAULT 0,
            aprobada_por TEXT, aprobada_en TEXT, datos TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE(id, vertical),
            FOREIGN KEY (serie_id, vertical) REFERENCES series(id, vertical)
        );
        CREATE INDEX IF NOT EXISTS piezas_vertical_estado ON piezas(vertical, estado);
        CREATE TABLE IF NOT EXISTS proveniencia (
            id TEXT PRIMARY KEY, pieza_id TEXT NOT NULL, tipo TEXT NOT NULL,
            detalle TEXT NOT NULL, actor TEXT, creado_en TEXT NOT NULL,
            FOREIGN KEY (pieza_id) REFERENCES piezas(id)
        );
        CREATE INDEX IF NOT EXISTS proveniencia_pieza ON proveniencia(pieza_id, creado_en);
        CREATE TABLE IF NOT EXISTS cuentas (
            id TEXT PRIMARY KEY, vertical TEXT NOT NULL, plataforma TEXT NOT NULL,
            handle TEXT NOT NULL, estado TEXT NOT NULL, proveedor TEXT NOT NULL DEFAULT '',
            cuota_diaria INTEGER NOT NULL DEFAULT 0, ventana_horaria TEXT NOT NULL DEFAULT '',
            secreto_ref TEXT NOT NULL DEFAULT '', errores_consecutivos INTEGER NOT NULL DEFAULT 0,
            motivo_pausa TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE(plataforma, handle), UNIQUE(id, vertical)
        );
        CREATE TABLE IF NOT EXISTS publicaciones (
            id TEXT PRIMARY KEY, vertical TEXT NOT NULL, pieza_id TEXT NOT NULL, cuenta_id TEXT NOT NULL,
            variante TEXT NOT NULL, huella TEXT NOT NULL, estado TEXT NOT NULL,
            publicar_en TEXT NOT NULL, id_plataforma TEXT, error TEXT,
            intentos INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE(pieza_id, cuenta_id),
            FOREIGN KEY (pieza_id, vertical) REFERENCES piezas(id, vertical),
            FOREIGN KEY (cuenta_id, vertical) REFERENCES cuentas(id, vertical)
        );
        CREATE INDEX IF NOT EXISTS publicaciones_vertical_estado ON publicaciones(vertical, estado);
        CREATE INDEX IF NOT EXISTS publicaciones_huella ON publicaciones(huella);
        CREATE TABLE IF NOT EXISTS control (
            clave TEXT PRIMARY KEY, valor TEXT NOT NULL, updated_at TEXT NOT NULL
        );
    """)


@contextmanager
def _conexion(tenant: str) -> Iterator[sqlite3.Connection]:
    path = _ruta(tenant)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        db = sqlite3.connect(path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        _crear_esquema(db)
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()


def _fila_pieza(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["datos"] = json.loads(data["datos"])
    data["qa_ok"] = None if data["qa_ok"] is None else bool(data["qa_ok"])
    data["etiqueta_ia"] = bool(data["etiqueta_ia"])
    return data


def _fila_serie(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["activa"] = bool(data["activa"])
    return data


def _fila_cuenta(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def _fila_publicacion(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["variante"] = json.loads(data["variante"])
    return data


def _actor() -> str | None:
    from shared import tenant_ctx

    actor = tenant_ctx.field("agente")
    return actor.strip() if actor and actor.strip() else None


def _registrar_proveniencia(
    db: sqlite3.Connection, pieza_id: str, tipo: str, detalle: Any, actor: str | None
) -> None:
    db.execute(
        "INSERT INTO proveniencia(id, pieza_id, tipo, detalle, actor, creado_en) VALUES (?, ?, ?, ?, ?, ?)",
        (uuid.uuid4().hex, pieza_id, tipo, _json(detalle), actor, _ahora()),
    )


def _obtener_pieza(db: sqlite3.Connection, vertical: str, pieza_id: str) -> sqlite3.Row | None:
    return db.execute(
        "SELECT * FROM piezas WHERE id=? AND vertical=?", (pieza_id, vertical)
    ).fetchone()


def _obtener_cuenta(db: sqlite3.Connection, vertical: str, cuenta_id: str) -> sqlite3.Row | None:
    return db.execute(
        "SELECT * FROM cuentas WHERE id=? AND vertical=?", (cuenta_id, vertical)
    ).fetchone()


def _obtener_publicacion(db: sqlite3.Connection, vertical: str, publicacion_id: str) -> sqlite3.Row | None:
    return db.execute(
        "SELECT * FROM publicaciones WHERE id=? AND vertical=?", (publicacion_id, vertical)
    ).fetchone()


def _cambiar_estado(
    db: sqlite3.Connection, pieza: sqlite3.Row, nuevo: str, actor: str | None, motivo: str = ""
) -> None:
    anterior = pieza["estado"]
    db.execute(
        "UPDATE piezas SET estado=?, updated_at=? WHERE id=? AND vertical=?",
        (nuevo, _ahora(), pieza["id"], pieza["vertical"]),
    )
    detalle: dict[str, Any] = {"desde": anterior, "hasta": nuevo}
    if motivo:
        detalle["motivo"] = motivo
    _registrar_proveniencia(db, pieza["id"], "estado", detalle, actor)


def _proximo_estado(pieza: sqlite3.Row) -> list[str]:
    estado = pieza["estado"]
    index = ESTADOS_PIEZA.index(estado) if estado in ESTADOS_PIEZA else -1
    permitidos = (
        [ESTADOS_PIEZA[index + 1]]
        if 0 <= index < 7 and estado != "qa"
        else []
    )
    if estado == "qa" and pieza["qa_ok"] == 0:
        permitidos.append("producida")
    if estado not in ("publicada", "medida", "descartada"):
        permitidos.append("descartada")
    return permitidos


def _no_existe_recurso() -> ValueError:
    return ValueError("No existe en este departamento.")


def crear_serie(tenant: str, vertical: str, nombre: str, descripcion: str = "", cadencia: str = "") -> dict[str, Any]:
    nombre = (nombre or "").strip()
    if not nombre:
        raise ValueError("El nombre de la serie es obligatorio.")
    now, ident = _ahora(), uuid.uuid4().hex
    with _conexion(tenant) as db:
        db.execute(
            "INSERT INTO series(id, vertical, nombre, descripcion, cadencia, activa, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
            (ident, vertical, nombre, (descripcion or "").strip(), (cadencia or "").strip(), now, now),
        )
        row = db.execute("SELECT * FROM series WHERE id=? AND vertical=?", (ident, vertical)).fetchone()
        return _fila_serie(row)


def listar_series(tenant: str, vertical: str) -> list[dict[str, Any]]:
    with _conexion(tenant) as db:
        rows = db.execute(
            "SELECT * FROM series WHERE vertical=? ORDER BY created_at DESC, id", (vertical,)
        ).fetchall()
        return [_fila_serie(row) for row in rows]


def crear_pieza(
    tenant: str, vertical: str, titulo: str, formato: str, serie_id: str = "", datos_json: str = ""
) -> dict[str, Any]:
    titulo, formato = (titulo or "").strip(), (formato or "").strip()
    if not titulo:
        raise ValueError("El título de la pieza es obligatorio.")
    if not formato:
        raise ValueError("El formato de la pieza es obligatorio.")
    try:
        datos = json.loads(datos_json) if datos_json else {}
    except json.JSONDecodeError as exc:
        raise ValueError("datos_json debe contener JSON válido.") from exc
    if not isinstance(datos, dict):
        raise ValueError("datos_json debe contener un objeto JSON.")
    serie_id = (serie_id or "").strip() or None
    now, ident = _ahora(), uuid.uuid4().hex
    with _conexion(tenant) as db:
        if serie_id and db.execute(
            "SELECT 1 FROM series WHERE id=? AND vertical=?", (serie_id, vertical)
        ).fetchone() is None:
            raise ValueError("La serie no existe en este departamento.")
        db.execute(
            "INSERT INTO piezas(id, vertical, serie_id, titulo, formato, estado, qa_ok, etiqueta_ia, "
            "aprobada_por, aprobada_en, datos, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, 'idea', NULL, 0, NULL, NULL, ?, ?, ?)",
            (ident, vertical, serie_id, titulo, formato, _json(datos), now, now),
        )
        return _fila_pieza(_obtener_pieza(db, vertical, ident))


def listar_piezas(
    tenant: str, vertical: str, estado: str = "", serie_id: str = "", limite: int = 50
) -> list[dict[str, Any]]:
    query = "SELECT * FROM piezas WHERE vertical=?"
    args: list[Any] = [vertical]
    if estado:
        query += " AND estado=?"
        args.append(estado)
    if serie_id:
        query += " AND serie_id=?"
        args.append(serie_id)
    query += " ORDER BY created_at DESC, id LIMIT ?"
    args.append(max(1, min(int(limite or 50), 200)))
    with _conexion(tenant) as db:
        rows = db.execute(query, args).fetchall()
        return [_fila_pieza(row) for row in rows]


def ver_pieza(tenant: str, vertical: str, pieza_id: str) -> dict[str, Any]:
    with _conexion(tenant) as db:
        pieza = _obtener_pieza(db, vertical, pieza_id)
        if pieza is None:
            raise _no_existe_recurso()
        proveniencia = db.execute(
            "SELECT p.id, p.pieza_id, p.tipo, p.detalle, p.actor, p.creado_en "
            "FROM proveniencia p JOIN piezas x ON x.id=p.pieza_id "
            "WHERE p.pieza_id=? AND x.vertical=? ORDER BY p.creado_en, p.id",
            (pieza_id, vertical),
        ).fetchall()
        publicaciones = db.execute(
            "SELECT * FROM publicaciones WHERE pieza_id=? AND vertical=? ORDER BY created_at, id",
            (pieza_id, vertical),
        ).fetchall()
        hist = [dict(row) for row in proveniencia]
        for row in hist:
            row["detalle"] = json.loads(row["detalle"])
        return {
            "pieza": _fila_pieza(pieza),
            "proveniencia": hist,
            "publicaciones": [_fila_publicacion(row) for row in publicaciones],
        }


def cambiar_estado(
    tenant: str, vertical: str, pieza_id: str, estado: str, motivo: str = "", actor: str | None = None
) -> dict[str, Any]:
    estado = (estado or "").strip().lower()
    with _conexion(tenant) as db:
        pieza = _obtener_pieza(db, vertical, pieza_id)
        if pieza is None:
            raise _no_existe_recurso()
        permitidos = _proximo_estado(pieza)
        if estado not in permitidos:
            opciones = ", ".join(permitidos) if permitidos else "ninguno"
            raise ValueError(f"Transición no válida desde «{pieza['estado']}». Estados siguientes permitidos: {opciones}.")
        _cambiar_estado(db, pieza, estado, actor, (motivo or "").strip())
        return _fila_pieza(_obtener_pieza(db, vertical, pieza_id))


def registrar_qa(
    tenant: str, vertical: str, pieza_id: str, ok: bool, motivo: str, actor: str | None = None
) -> dict[str, Any]:
    with _conexion(tenant) as db:
        pieza = _obtener_pieza(db, vertical, pieza_id)
        if pieza is None:
            raise _no_existe_recurso()
        if pieza["estado"] != "qa":
            raise ValueError("La pieza debe estar en estado qa para registrar su revisión.")
        now = _ahora()
        db.execute("UPDATE piezas SET qa_ok=?, updated_at=? WHERE id=? AND vertical=?",
                   (int(bool(ok)), now, pieza_id, vertical))
        _registrar_proveniencia(db, pieza_id, "qa", {"ok": bool(ok), "motivo": (motivo or "").strip()}, actor)
        return _fila_pieza(_obtener_pieza(db, vertical, pieza_id))


def marcar_etiqueta_ia(
    tenant: str, vertical: str, pieza_id: str, actor: str | None = None
) -> dict[str, Any]:
    with _conexion(tenant) as db:
        pieza = _obtener_pieza(db, vertical, pieza_id)
        if pieza is None:
            raise _no_existe_recurso()
        now = _ahora()
        db.execute("UPDATE piezas SET etiqueta_ia=1, updated_at=? WHERE id=? AND vertical=?",
                   (now, pieza_id, vertical))
        _registrar_proveniencia(db, pieza_id, "etiqueta_ia", {"marcada": True}, actor)
        return _fila_pieza(_obtener_pieza(db, vertical, pieza_id))


def aprobar_pieza(
    tenant: str, vertical: str, pieza_id: str, aprobador: str, actor: str | None = None
) -> dict[str, Any]:
    aprobador = (aprobador or "").strip()
    with _conexion(tenant) as db:
        pieza = _obtener_pieza(db, vertical, pieza_id)
        if pieza is None:
            raise _no_existe_recurso()
        if pieza["estado"] != "qa":
            raise ValueError("Solo se puede aprobar una pieza en estado qa.")
        if not pieza["qa_ok"]:
            raise ValueError("La pieza necesita una revisión QA aprobada antes de aprobarse.")
        if not pieza["etiqueta_ia"]:
            raise ValueError("La pieza necesita la etiqueta de contenido generado con IA antes de aprobarse.")
        if not aprobador:
            raise ValueError("Falta el aprobador.")
        now = _ahora()
        db.execute(
            "UPDATE piezas SET estado='aprobada', aprobada_por=?, aprobada_en=?, updated_at=? "
            "WHERE id=? AND vertical=?",
            (aprobador, now, now, pieza_id, vertical),
        )
        _registrar_proveniencia(
            db, pieza_id, "estado", {"desde": "qa", "hasta": "aprobada", "aprobador": aprobador}, actor
        )
        return _fila_pieza(_obtener_pieza(db, vertical, pieza_id))


def registrar_proveniencia(
    tenant: str, vertical: str, pieza_id: str, tipo: str, detalle_json: str, actor: str | None = None
) -> dict[str, Any]:
    tipo = (tipo or "").strip()
    if not tipo:
        raise ValueError("El tipo de proveniencia es obligatorio.")
    try:
        detalle = json.loads(detalle_json) if detalle_json else {}
    except json.JSONDecodeError as exc:
        raise ValueError("detalle_json debe contener JSON válido.") from exc
    with _conexion(tenant) as db:
        if _obtener_pieza(db, vertical, pieza_id) is None:
            raise _no_existe_recurso()
        ident = uuid.uuid4().hex
        creado = _ahora()
        db.execute(
            "INSERT INTO proveniencia(id, pieza_id, tipo, detalle, actor, creado_en) VALUES (?, ?, ?, ?, ?, ?)",
            (ident, pieza_id, tipo, _json(detalle), actor, creado),
        )
        return {"id": ident, "pieza_id": pieza_id, "tipo": tipo, "detalle": detalle, "actor": actor, "creado_en": creado}


def registrar_cuenta(
    tenant: str,
    vertical: str,
    plataforma: str,
    handle: str,
    proveedor: str = "",
    cuota_diaria: int = 0,
    ventana_horaria: str = "",
    secreto_ref: str = "",
) -> dict[str, Any]:
    plataforma = (plataforma or "").strip().lower()
    handle = (handle or "").strip().lstrip("@").strip()
    if plataforma not in PLATAFORMAS:
        raise ValueError(f"Plataforma no válida. Usa una de: {', '.join(PLATAFORMAS)}.")
    if not handle:
        raise ValueError("El identificador de la cuenta es obligatorio.")
    try:
        cuota_diaria = int(cuota_diaria)
    except (TypeError, ValueError) as exc:
        raise ValueError("La cuota diaria debe ser un entero mayor o igual a cero.") from exc
    if cuota_diaria < 0:
        raise ValueError("La cuota diaria debe ser un entero mayor o igual a cero.")
    ident, now = uuid.uuid4().hex, _ahora()
    try:
        with _conexion(tenant) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO cuentas(id, vertical, plataforma, handle, estado, proveedor, cuota_diaria, "
                "ventana_horaria, secreto_ref, errores_consecutivos, motivo_pausa, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, 'activa', ?, ?, ?, ?, 0, NULL, ?, ?)",
                (ident, vertical, plataforma, handle, (proveedor or "").strip(), cuota_diaria,
                 (ventana_horaria or "").strip(), (secreto_ref or "").strip(), now, now),
            )
            return _fila_cuenta(_obtener_cuenta(db, vertical, ident))
    except sqlite3.IntegrityError as exc:
        raise ValueError("No se pudo registrar la cuenta.") from exc


def listar_cuentas(tenant: str, vertical: str) -> list[dict[str, Any]]:
    with _conexion(tenant) as db:
        rows = db.execute(
            "SELECT * FROM cuentas WHERE vertical=? ORDER BY plataforma, handle, id", (vertical,)
        ).fetchall()
        return [_fila_cuenta(row) for row in rows]


def pausar_cuenta(tenant: str, vertical: str, cuenta_id: str, motivo: str) -> dict[str, Any]:
    with _conexion(tenant) as db:
        cuenta = _obtener_cuenta(db, vertical, cuenta_id)
        if cuenta is None:
            raise _no_existe_recurso()
        db.execute(
            "UPDATE cuentas SET estado='pausada', motivo_pausa=?, updated_at=? WHERE id=? AND vertical=?",
            ((motivo or "").strip(), _ahora(), cuenta_id, vertical),
        )
        return _fila_cuenta(_obtener_cuenta(db, vertical, cuenta_id))


def reanudar_cuenta(tenant: str, vertical: str, cuenta_id: str) -> dict[str, Any]:
    with _conexion(tenant) as db:
        if _obtener_cuenta(db, vertical, cuenta_id) is None:
            raise _no_existe_recurso()
        db.execute(
            "UPDATE cuentas SET estado='activa', errores_consecutivos=0, motivo_pausa=NULL, updated_at=? "
            "WHERE id=? AND vertical=?",
            (_ahora(), cuenta_id, vertical),
        )
        return _fila_cuenta(_obtener_cuenta(db, vertical, cuenta_id))


def _control_detencion(db: sqlite3.Connection) -> dict[str, Any] | None:
    row = db.execute("SELECT valor FROM control WHERE clave=?", (_DETENIDO,)).fetchone()
    return json.loads(row["valor"]) if row else None


def detener_publicacion(tenant: str, motivo: str, actor: str | None = None) -> dict[str, Any]:
    valor = {"motivo": (motivo or "").strip(), "actor": actor, "detenido_en": _ahora()}
    with _conexion(tenant) as db:
        db.execute(
            "INSERT INTO control(clave, valor, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor, updated_at=excluded.updated_at",
            (_DETENIDO, _json(valor), _ahora()),
        )
        return {"publicacion_detenida": True, **valor}


def reanudar_publicacion(tenant: str) -> dict[str, Any]:
    with _conexion(tenant) as db:
        db.execute("DELETE FROM control WHERE clave=?", (_DETENIDO,))
        return {"publicacion_detenida": False}


def _parse_fecha(valor: str) -> str:
    raw = (valor or "").strip()
    if not raw:
        raise ValueError("Falta la fecha de publicación en formato ISO 8601.")
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        fecha = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError("La fecha de publicación debe tener formato ISO 8601.") from exc
    if fecha.tzinfo is None:
        fecha = fecha.replace(tzinfo=UTC)
    return fecha.astimezone(UTC).isoformat()


def _normalizar_variante(valor: Any) -> tuple[str, str]:
    def normalizar(item: Any) -> Any:
        if isinstance(item, str):
            return " ".join(item.lower().split())
        if isinstance(item, list):
            return [normalizar(x) for x in item]
        if isinstance(item, dict):
            return {str(k): normalizar(v) for k, v in item.items()}
        return item

    canonico = json.dumps(normalizar(valor), ensure_ascii=False, sort_keys=True, separators=(",", ":")).lower()
    canonico = " ".join(canonico.split())
    return canonico, hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _bloqueo(codigo: str, motivo: str) -> dict[str, Any]:
    return {"ok": False, "bloqueo": codigo, "motivo": motivo}


def _cuota_disponible(db: sqlite3.Connection, vertical: str, cuenta: sqlite3.Row, fecha: str) -> bool:
    cuota = int(cuenta["cuota_diaria"] or 0)
    if cuota == 0:
        return True
    return _usados_hoy(db, vertical, cuenta["id"], fecha) < cuota


def _usados_hoy(db: sqlite3.Connection, vertical: str, cuenta_id: str, fecha: str) -> int:
    estados = ", ".join("?" for _ in _ESTADOS_CONSUMEN_CUOTA)
    usados = db.execute(
        "SELECT COUNT(*) FROM publicaciones WHERE vertical=? AND cuenta_id=? "
        f"AND estado IN ({estados}) AND substr(publicar_en, 1, 10)=?",
        (vertical, cuenta_id, *_ESTADOS_CONSUMEN_CUOTA, fecha),
    ).fetchone()[0]
    return int(usados)


def listar_destinos(
    tenant: str, vertical: str, pieza_id: str, plataforma: str = ""
) -> dict[str, Any]:
    plataforma = (plataforma or "").strip().lower()
    with _conexion(tenant) as db:
        if _obtener_pieza(db, vertical, pieza_id) is None:
            raise _no_existe_recurso()
        if _control_detencion(db):
            return {"destinos": [], "publicacion_detenida": True}
        query = "SELECT * FROM cuentas WHERE vertical=? AND estado='activa'"
        args: list[Any] = [vertical]
        if plataforma:
            query += " AND plataforma=?"
            args.append(plataforma)
        query += " ORDER BY plataforma, handle, id"
        cuentas = db.execute(query, args).fetchall()
        fecha = datetime.now(UTC).date().isoformat()
        destinos = []
        for cuenta in cuentas:
            cuota = int(cuenta["cuota_diaria"] or 0)
            usados = _usados_hoy(db, vertical, cuenta["id"], fecha)
            if cuota and usados >= cuota:
                continue
            destino = _fila_cuenta(cuenta)
            destino["cuota_restante"] = None if cuota == 0 else max(0, cuota - usados)
            destinos.append(destino)
        return {"destinos": destinos, "publicacion_detenida": False}


def _normalizar_publicacion(row: sqlite3.Row) -> dict[str, Any]:
    return _fila_publicacion(row)


def preparar_publicacion(
    tenant: str,
    vertical: str,
    pieza_id: str,
    cuenta_id: str,
    variante_json: str,
    publicar_en_iso: str,
    actor: str | None = None,
) -> dict[str, Any]:
    try:
        variante = json.loads(variante_json) if variante_json else {}
    except json.JSONDecodeError as exc:
        raise ValueError("variante_json debe contener JSON válido.") from exc
    if not isinstance(variante, dict):
        raise ValueError("variante_json debe contener un objeto JSON.")
    _, huella = _normalizar_variante(variante)
    publicar_en = _parse_fecha(publicar_en_iso)
    with _conexion(tenant) as db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT * FROM publicaciones WHERE vertical=? AND pieza_id=? AND cuenta_id=?",
            (vertical, pieza_id, cuenta_id),
        ).fetchone()
        if existing:
            return {"ok": True, "existente": True, "publicacion": _normalizar_publicacion(existing)}
        pieza = _obtener_pieza(db, vertical, pieza_id)
        cuenta = _obtener_cuenta(db, vertical, cuenta_id)
        if pieza is None or cuenta is None:
            return _bloqueo("vertical", "La pieza o cuenta no existe en este departamento.")
        if (
            pieza["estado"] not in ("aprobada", "programada")
            or not pieza["qa_ok"]
            or not pieza["etiqueta_ia"]
            or not pieza["aprobada_por"]
        ):
            return _bloqueo(
                "aprobacion",
                "La pieza debe estar aprobada y tener QA, etiqueta de IA y aprobador registrados.",
            )
        if cuenta["estado"] != "activa":
            return _bloqueo("cuenta_inactiva", "La cuenta de destino no está activa.")
        if _control_detencion(db):
            return _bloqueo("detenido", "La publicación está detenida para esta empresa.")
        dia = publicar_en[:10]
        if not _cuota_disponible(db, vertical, cuenta, dia):
            return _bloqueo("cuota", "La cuenta ha alcanzado su cuota diaria de publicaciones.")
        if db.execute("SELECT 1 FROM publicaciones WHERE huella=? LIMIT 1", (huella,)).fetchone():
            return _bloqueo("variante_repetida", "La misma variante ya se preparó para esta empresa.")
        ident, now = uuid.uuid4().hex, _ahora()
        try:
            db.execute(
                "INSERT INTO publicaciones(id, vertical, pieza_id, cuenta_id, variante, huella, estado, "
                "publicar_en, id_plataforma, error, intentos, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, 'preparada', ?, NULL, NULL, 0, ?, ?)",
                (ident, vertical, pieza_id, cuenta_id, _json(variante), huella, publicar_en, now, now),
            )
        except sqlite3.IntegrityError as exc:
            if "publicaciones.pieza_id, publicaciones.cuenta_id" in str(exc):
                existing = db.execute(
                    "SELECT * FROM publicaciones WHERE vertical=? AND pieza_id=? AND cuenta_id=?",
                    (vertical, pieza_id, cuenta_id),
                ).fetchone()
                if existing:
                    return {"ok": True, "existente": True, "publicacion": _normalizar_publicacion(existing)}
            raise
        if pieza["estado"] == "aprobada":
            _cambiar_estado(db, pieza, "programada", actor)
        row = _obtener_publicacion(db, vertical, ident)
        return {"ok": True, "existente": False, "publicacion": _normalizar_publicacion(row)}


def verificar_identidad(
    tenant: str, vertical: str, publicacion_id: str, handle_observado: str, actor: str | None = None
) -> dict[str, Any]:
    observado = (handle_observado or "").strip().lstrip("@").casefold()
    with _conexion(tenant) as db:
        row = _obtener_publicacion(db, vertical, publicacion_id)
        if row is None:
            raise _no_existe_recurso()
        cuenta = _obtener_cuenta(db, vertical, row["cuenta_id"])
        if cuenta is None:
            raise _no_existe_recurso()
        esperado = (cuenta["handle"] or "").strip().lstrip("@").casefold()
        if observado != esperado:
            motivo = "La identidad observada no coincide con la cuenta de destino."
            db.execute(
                "UPDATE publicaciones SET estado='bloqueada', error=?, updated_at=? WHERE id=? AND vertical=?",
                (motivo, _ahora(), publicacion_id, vertical),
            )
            _registrar_proveniencia(
                db, row["pieza_id"], "identidad_publicacion",
                {"publicacion_id": publicacion_id, "esperado_coincide": False}, actor,
            )
            return _bloqueo("identidad", motivo)
        _registrar_proveniencia(
            db, row["pieza_id"], "identidad_publicacion",
            {"publicacion_id": publicacion_id, "esperado_coincide": True}, actor,
        )
        return {"ok": True, "publicacion_id": publicacion_id, "identidad_verificada": True}


def registrar_resultado(
    tenant: str,
    vertical: str,
    publicacion_id: str,
    ok: bool,
    id_plataforma: str = "",
    error: str = "",
    actor: str | None = None,
) -> dict[str, Any]:
    with _conexion(tenant) as db:
        db.execute("BEGIN IMMEDIATE")
        publicacion = _obtener_publicacion(db, vertical, publicacion_id)
        if publicacion is None:
            raise _no_existe_recurso()
        if publicacion["estado"] == "bloqueada":
            raise ValueError("La publicación está bloqueada y no admite resultado.")
        cuenta = _obtener_cuenta(db, vertical, publicacion["cuenta_id"])
        if cuenta is None:
            raise _no_existe_recurso()
        pieza = _obtener_pieza(db, vertical, publicacion["pieza_id"])
        now = _ahora()
        if ok:
            db.execute(
                "UPDATE publicaciones SET estado='publicada', id_plataforma=?, error=NULL, updated_at=? "
                "WHERE id=? AND vertical=?",
                ((id_plataforma or "").strip() or None, now, publicacion_id, vertical),
            )
            db.execute(
                "UPDATE cuentas SET errores_consecutivos=0, updated_at=? WHERE id=? AND vertical=?",
                (now, cuenta["id"], vertical),
            )
            if pieza and pieza["estado"] == "programada":
                _cambiar_estado(db, pieza, "publicada", actor)
            _registrar_proveniencia(
                db, publicacion["pieza_id"], "resultado_publicacion",
                {"publicacion_id": publicacion_id, "ok": True, "id_plataforma": (id_plataforma or "").strip()},
                actor,
            )
        else:
            motivo = (error or "La publicación no se completó.").strip()
            intentos = int(publicacion["intentos"] or 0) + 1
            errores = int(cuenta["errores_consecutivos"] or 0) + 1
            db.execute(
                "UPDATE publicaciones SET estado='error', error=?, intentos=?, updated_at=? "
                "WHERE id=? AND vertical=?",
                (motivo, intentos, now, publicacion_id, vertical),
            )
            pausa = "3 errores consecutivos en publicaciones" if errores >= 3 else cuenta["motivo_pausa"]
            estado = "pausada" if errores >= 3 else cuenta["estado"]
            db.execute(
                "UPDATE cuentas SET errores_consecutivos=?, estado=?, motivo_pausa=?, updated_at=? "
                "WHERE id=? AND vertical=?",
                (errores, estado, pausa, now, cuenta["id"], vertical),
            )
            _registrar_proveniencia(
                db, publicacion["pieza_id"], "resultado_publicacion",
                {"publicacion_id": publicacion_id, "ok": False, "error": motivo, "intentos": intentos},
                actor,
            )
        resultado = _obtener_publicacion(db, vertical, publicacion_id)
        cuenta_resultado = _obtener_cuenta(db, vertical, cuenta["id"])
        return {
            "publicacion": _normalizar_publicacion(resultado),
            "cuenta": _fila_cuenta(cuenta_resultado),
        }


def listar_publicaciones(
    tenant: str, vertical: str, estado: str = "", cuenta_id: str = "", limite: int = 50
) -> list[dict[str, Any]]:
    query = "SELECT * FROM publicaciones WHERE vertical=?"
    args: list[Any] = [vertical]
    if estado:
        query += " AND estado=?"
        args.append(estado)
    if cuenta_id:
        query += " AND cuenta_id=?"
        args.append(cuenta_id)
    query += " ORDER BY publicar_en DESC, id LIMIT ?"
    args.append(max(1, min(int(limite or 50), 200)))
    with _conexion(tenant) as db:
        rows = db.execute(query, args).fetchall()
        return [_normalizar_publicacion(row) for row in rows]


def estado_contenidos(tenant: str, vertical: str) -> dict[str, Any]:
    with _conexion(tenant) as db:
        conteos = {estado: 0 for estado in ESTADOS_PIEZA}
        rows = db.execute(
            "SELECT estado, COUNT(*) AS total FROM piezas WHERE vertical=? GROUP BY estado", (vertical,)
        ).fetchall()
        conteos.update({row["estado"]: int(row["total"]) for row in rows})
        cuentas = int(db.execute("SELECT COUNT(*) FROM cuentas WHERE vertical=?", (vertical,)).fetchone()[0])
        detenido = _control_detencion(db)
        return {
            "conteos": conteos,
            "cuentas": cuentas,
            "publicacion_detenida": bool(detenido),
            "motivo_detencion": detenido.get("motivo") if detenido else None,
        }
