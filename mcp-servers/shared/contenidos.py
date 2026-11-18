"""Almacén aislado por empresa y departamento para el flujo de contenidos."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

PLATAFORMAS = ("instagram", "facebook", "tiktok", "telegram", "youtube", "wordpress")
ESTADOS_PIEZA = ("borrador", "idea", "guion", "producida", "qa", "aprobada", "programada", "publicada", "medida", "descartada")
_LOCK = threading.RLock()
_DETENIDO = "publicacion_detenida"
_ESTADOS_CONSUMEN_CUOTA = ("preparada", "publicada", "error")
PRIORIDADES = ("alta", "media", "baja")
# Estados con fecha prevista que cuentan como «día cubierto» del calendario.
ESTADOS_PLANIFICADOS = ("guion", "producida", "qa", "aprobada", "programada", "publicada")
ESTADOS_TERMINALES = ("publicada", "medida", "descartada")
_PREFIJO_RE = re.compile(r"^[A-Z]{2,5}$")
_TIPO_RE = re.compile(r"^[a-z][a-z_]{2,29}$")
# Prefijo del código legible de cada tipo de registro (el resto usa las 3 primeras letras).
PREFIJOS_REGISTRO = {"compromiso": "MAR", "conclusion": "CON", "radar": "RAD", "emision": "EMI", "metrica": "MET"}
_PIEZA_COLS_NUEVAS = ("codigo", "prioridad", "fecha_prevista", "responsable")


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
        CREATE TABLE IF NOT EXISTS registros (
            id TEXT PRIMARY KEY, vertical TEXT NOT NULL, tipo TEXT NOT NULL, codigo TEXT NOT NULL,
            clave TEXT, estado TEXT NOT NULL DEFAULT '', fecha TEXT, pieza_id TEXT,
            datos TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE(vertical, tipo, codigo)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS registros_clave ON registros(vertical, tipo, clave)
            WHERE clave IS NOT NULL;
        CREATE INDEX IF NOT EXISTS registros_tipo ON registros(vertical, tipo, estado, fecha);
    """)
    _migrar(db)


# Columnas que el código espera, por tabla. Las BD creadas con esquemas anteriores (o a mano) se
# completan con ALTER TABLE al abrirlas; nunca se borra ni se renombra nada.
_COLUMNAS = {
    "series": {
        "descripcion": "TEXT NOT NULL DEFAULT ''", "cadencia": "TEXT NOT NULL DEFAULT ''",
        "activa": "INTEGER NOT NULL DEFAULT 1", "created_at": "TEXT", "updated_at": "TEXT",
    },
    "piezas": {
        "serie_id": "TEXT", "qa_ok": "INTEGER", "etiqueta_ia": "INTEGER NOT NULL DEFAULT 0",
        "aprobada_por": "TEXT", "aprobada_en": "TEXT", "datos": "TEXT NOT NULL DEFAULT '{}'",
        "created_at": "TEXT", "updated_at": "TEXT",
        **{c: "TEXT" for c in _PIEZA_COLS_NUEVAS},
    },
    "cuentas": {
        "proveedor": "TEXT NOT NULL DEFAULT ''", "cuota_diaria": "INTEGER NOT NULL DEFAULT 0",
        "ventana_horaria": "TEXT NOT NULL DEFAULT ''", "secreto_ref": "TEXT NOT NULL DEFAULT ''",
        "errores_consecutivos": "INTEGER NOT NULL DEFAULT 0", "motivo_pausa": "TEXT",
        "created_at": "TEXT", "updated_at": "TEXT",
    },
}


def _migrar(db: sqlite3.Connection) -> None:
    """Completa BD de esquemas anteriores: columnas que falten, datos_json → datos e índices."""
    for tabla, esperadas in _COLUMNAS.items():
        columnas = {row[1] for row in db.execute(f"PRAGMA table_info({tabla})").fetchall()}
        for columna, tipo in esperadas.items():
            if columna not in columnas:
                db.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}")
                if tabla == "piezas" and columna == "datos" and "datos_json" in columnas:
                    db.execute("UPDATE piezas SET datos=COALESCE(NULLIF(datos_json, ''), '{}')")
    # Claves padre de las FK compuestas (en BD antiguas faltaba UNIQUE(id, vertical)).
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS series_id_vertical ON series(id, vertical)")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS piezas_id_vertical ON piezas(id, vertical)")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS cuentas_id_vertical ON cuentas(id, vertical)")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS piezas_codigo ON piezas(vertical, codigo)")
    db.execute("CREATE INDEX IF NOT EXISTS piezas_vertical_fecha ON piezas(vertical, fecha_prevista)")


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


# Nombre editorial (el que leen las personas y el seguimiento de procesos) de cada estado de la BD.
ESTADOS_EDITORIALES = {
    "borrador": "Borrador",
    "idea": "Pendiente",
    "guion": "Planificado",
    "producida": "Pendiente de Revisión",
    "aprobada": "Aprobado",
    "programada": "Programado",
    "publicada": "Publicado",
    "medida": "Publicado",
    "descartada": "Descartado",
}


def estado_editorial(estado: str, qa_ok: bool | None) -> str:
    if estado == "qa":
        return {None: "En revisión", False: "Devuelto", True: "Revisado"}[qa_ok]
    return ESTADOS_EDITORIALES.get(estado, estado)


def _fila_pieza(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["datos"] = json.loads(data["datos"])
    data["qa_ok"] = None if data["qa_ok"] is None else bool(data["qa_ok"])
    data["etiqueta_ia"] = bool(data["etiqueta_ia"])
    data["estado_editorial"] = estado_editorial(data["estado"], data["qa_ok"])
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
    ref = (pieza_id or "").strip()
    return db.execute(
        "SELECT * FROM piezas WHERE vertical=? AND (id=? OR codigo=?)", (vertical, ref, ref.upper())
    ).fetchone()


def resolver_pieza_id(tenant: str, vertical: str, ref: str) -> str:
    """Id interno de una pieza a partir de su id o de su código legible (p. ej. PYM-2026-0007)."""
    with _conexion(tenant) as db:
        pieza = _obtener_pieza(db, vertical, ref)
        if pieza is None:
            raise _no_existe_recurso()
        return pieza["id"]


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
        if 0 <= index < ESTADOS_PIEZA.index("medida") and estado != "qa"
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


# ─────────────────────────── prefijo y códigos legibles ───────────────────────────


def _clave_prefijo(vertical: str) -> str:
    return f"prefijo:{vertical}"


def _prefijo(db: sqlite3.Connection, vertical: str) -> str | None:
    row = db.execute("SELECT valor FROM control WHERE clave=?", (_clave_prefijo(vertical),)).fetchone()
    return json.loads(row["valor"]).get("prefijo") if row else None


def configurar(tenant: str, vertical: str, prefijo: str, actor: str | None = None) -> dict[str, Any]:
    """Fija el prefijo de los códigos de pieza del departamento (p. ej. PYM → PYM-2026-0001)."""
    prefijo = (prefijo or "").strip().upper()
    if not _PREFIJO_RE.match(prefijo):
        raise ValueError("El prefijo debe tener de 2 a 5 letras mayúsculas sin acentos (p. ej. PYM).")
    with _conexion(tenant) as db:
        for row in db.execute("SELECT clave, valor FROM control WHERE clave LIKE 'prefijo:%'").fetchall():
            if row["clave"] != _clave_prefijo(vertical) and json.loads(row["valor"]).get("prefijo") == prefijo:
                raise ValueError(f"El prefijo {prefijo} ya lo usa otro departamento de la empresa.")
        actual = _prefijo(db, vertical)
        if actual and actual != prefijo and db.execute(
            "SELECT 1 FROM piezas WHERE vertical=? AND codigo IS NOT NULL LIMIT 1", (vertical,)
        ).fetchone():
            raise ValueError(f"El departamento ya tiene piezas con el prefijo {actual}: no se puede cambiar.")
        db.execute(
            "INSERT INTO control(clave, valor, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor, updated_at=excluded.updated_at",
            (_clave_prefijo(vertical), _json({"prefijo": prefijo, "actor": actor}), _ahora()),
        )
        return {"prefijo": prefijo}


def _siguiente_codigo(db: sqlite3.Connection, tabla: str, vertical: str, prefijo: str,
                      digitos: int = 4, tipo: str | None = None) -> str:
    anio = datetime.now(UTC).year
    base = f"{prefijo}-{anio}-"
    query = f"SELECT codigo FROM {tabla} WHERE vertical=? AND codigo LIKE ?"
    args: list[Any] = [vertical, f"{base}%"]
    if tipo:
        query += " AND tipo=?"
        args.append(tipo)
    mayor = 0
    for (codigo,) in db.execute(query, args).fetchall():
        sufijo = (codigo or "")[len(base):]
        if sufijo.isdigit():
            mayor = max(mayor, int(sufijo))
    return f"{base}{mayor + 1:0{digitos}d}"


def _fecha(valor: str, campo: str) -> str | None:
    valor = (valor or "").strip()
    if not valor:
        return None
    try:
        return date.fromisoformat(valor[:10]).isoformat()
    except ValueError as exc:
        raise ValueError(f"{campo} debe ser una fecha AAAA-MM-DD.") from exc


def _prioridad(valor: str) -> str | None:
    valor = (valor or "").strip().lower()
    if not valor:
        return None
    if valor not in PRIORIDADES:
        raise ValueError("La prioridad debe ser alta, media o baja.")
    return valor


def _objeto_json(texto: str, campo: str) -> dict[str, Any]:
    try:
        datos = json.loads(texto) if texto else {}
    except json.JSONDecodeError as exc:
        raise ValueError(f"{campo} debe contener JSON válido.") from exc
    if not isinstance(datos, dict):
        raise ValueError(f"{campo} debe contener un objeto JSON.")
    return datos


def _fusionar(actual: dict[str, Any], cambios: dict[str, Any]) -> dict[str, Any]:
    """Fusiona claves; un valor null borra la clave."""
    nuevo = dict(actual)
    for clave, valor in cambios.items():
        if valor is None:
            nuevo.pop(clave, None)
        else:
            nuevo[clave] = valor
    return nuevo


# ─────────────────────────── piezas (backlog editorial) ───────────────────────────


def crear_pieza(
    tenant: str, vertical: str, titulo: str, formato: str, serie_id: str = "", datos_json: str = "",
    estado: str = "idea", prioridad: str = "", fecha_prevista: str = "", responsable: str = "",
    actor: str | None = None,
) -> dict[str, Any]:
    titulo, formato = (titulo or "").strip(), (formato or "").strip()
    if not titulo:
        raise ValueError("El título de la pieza es obligatorio.")
    if not formato:
        raise ValueError("El formato de la pieza es obligatorio.")
    estado = (estado or "idea").strip().lower()
    if estado not in ("idea", "borrador"):
        raise ValueError("Una pieza nueva nace en estado idea o borrador.")
    datos = _objeto_json(datos_json, "datos_json")
    prioridad_n, fecha_n = _prioridad(prioridad), _fecha(fecha_prevista, "fecha_prevista")
    serie_id = (serie_id or "").strip() or None
    now, ident = _ahora(), uuid.uuid4().hex
    with _conexion(tenant) as db:
        if serie_id and db.execute(
            "SELECT 1 FROM series WHERE id=? AND vertical=?", (serie_id, vertical)
        ).fetchone() is None:
            raise ValueError("La serie no existe en este departamento.")
        prefijo = _prefijo(db, vertical)
        if not prefijo:
            raise ValueError(
                "El departamento no tiene prefijo de piezas. Llama a contenidos_configurar(prefijo=…) "
                "con el «Prefijo de piezas» de KB-MARCA y repite."
            )
        codigo = _siguiente_codigo(db, "piezas", vertical, prefijo)
        db.execute(
            "INSERT INTO piezas(id, vertical, serie_id, titulo, formato, estado, qa_ok, etiqueta_ia, "
            "aprobada_por, aprobada_en, datos, created_at, updated_at, codigo, prioridad, fecha_prevista, responsable) "
            "VALUES (?, ?, ?, ?, ?, ?, NULL, 0, NULL, NULL, ?, ?, ?, ?, ?, ?, ?)",
            (ident, vertical, serie_id, titulo, formato, estado, _json(datos), now, now,
             codigo, prioridad_n, fecha_n, (responsable or "").strip() or None),
        )
        _registrar_proveniencia(db, ident, "alta", {"codigo": codigo, "estado": estado}, actor)
        return _fila_pieza(_obtener_pieza(db, vertical, ident))


def actualizar_pieza(
    tenant: str, vertical: str, pieza_id: str, titulo: str = "", formato: str = "", serie_id: str = "",
    prioridad: str = "", fecha_prevista: str = "", responsable: str = "", datos_json: str = "",
    actor: str | None = None,
) -> dict[str, Any]:
    """Cambia campos del backlog sin tocar el estado. Valores vacíos = sin cambio; en datos_json, null borra."""
    cambios: dict[str, Any] = {}
    if (titulo or "").strip():
        cambios["titulo"] = titulo.strip()
    if (formato or "").strip():
        cambios["formato"] = formato.strip()
    if (prioridad or "").strip():
        cambios["prioridad"] = _prioridad(prioridad)
    if (fecha_prevista or "").strip():
        cambios["fecha_prevista"] = None if fecha_prevista.strip() == "-" else _fecha(fecha_prevista, "fecha_prevista")
    if (responsable or "").strip():
        cambios["responsable"] = responsable.strip()
    datos_cambio = _objeto_json(datos_json, "datos_json")
    with _conexion(tenant) as db:
        pieza = _obtener_pieza(db, vertical, pieza_id)
        if pieza is None:
            raise _no_existe_recurso()
        if (serie_id or "").strip():
            if db.execute("SELECT 1 FROM series WHERE id=? AND vertical=?", (serie_id.strip(), vertical)).fetchone() is None:
                raise ValueError("La serie no existe en este departamento.")
            cambios["serie_id"] = serie_id.strip()
        if datos_cambio:
            cambios["datos"] = _json(_fusionar(json.loads(pieza["datos"]), datos_cambio))
        if not cambios:
            raise ValueError("No hay nada que cambiar.")
        cambios["updated_at"] = _ahora()
        columnas = ", ".join(f"{c}=?" for c in cambios)
        db.execute(f"UPDATE piezas SET {columnas} WHERE id=? AND vertical=?", (*cambios.values(), pieza["id"], vertical))
        detalle = {k: v for k, v in cambios.items() if k not in ("datos", "updated_at")}
        if datos_cambio:
            detalle["datos"] = sorted(datos_cambio)
        _registrar_proveniencia(db, pieza["id"], "actualizacion", detalle, actor)
        return _fila_pieza(_obtener_pieza(db, vertical, pieza["id"]))


_ORDENES = {
    "reciente": "created_at DESC, id",
    "prioridad": "CASE prioridad WHEN 'alta' THEN 0 WHEN 'media' THEN 1 WHEN 'baja' THEN 2 ELSE 3 END, created_at, id",
    "fecha": "fecha_prevista IS NULL, fecha_prevista, CASE prioridad WHEN 'alta' THEN 0 WHEN 'media' THEN 1 WHEN 'baja' THEN 2 ELSE 3 END, id",
    "actualizacion": "updated_at DESC, id",
}


def listar_piezas(
    tenant: str, vertical: str, estado: str = "", serie_id: str = "", limite: int = 50,
    prioridad: str = "", responsable: str = "", fecha_desde: str = "", fecha_hasta: str = "",
    texto: str = "", orden: str = "reciente",
) -> list[dict[str, Any]]:
    """Filtra piezas. ``estado`` admite varios separados por comas (p. ej. «idea,borrador»)."""
    query = "SELECT * FROM piezas WHERE vertical=?"
    args: list[Any] = [vertical]
    estados = [e.strip().lower() for e in (estado or "").split(",") if e.strip()]
    if estados:
        query += f" AND estado IN ({','.join('?' * len(estados))})"
        args.extend(estados)
    if serie_id:
        query += " AND serie_id=?"
        args.append(serie_id)
    if (prioridad or "").strip():
        query += " AND prioridad=?"
        args.append(_prioridad(prioridad))
    if (responsable or "").strip():
        query += " AND responsable=?"
        args.append(responsable.strip())
    if (fecha_desde or "").strip():
        query += " AND fecha_prevista>=?"
        args.append(_fecha(fecha_desde, "fecha_desde"))
    if (fecha_hasta or "").strip():
        query += " AND fecha_prevista<=?"
        args.append(_fecha(fecha_hasta, "fecha_hasta"))
    if (texto or "").strip():
        patron = f"%{texto.strip().lower()}%"
        query += " AND (lower(titulo) LIKE ? OR lower(codigo) LIKE ? OR lower(datos) LIKE ?)"
        args.extend([patron, patron, patron])
    orden = (orden or "reciente").strip().lower()
    if orden not in _ORDENES:
        raise ValueError(f"orden debe ser uno de: {', '.join(_ORDENES)}.")
    query += f" ORDER BY {_ORDENES[orden]} LIMIT ?"
    args.append(max(1, min(int(limite or 50), 200)))
    with _conexion(tenant) as db:
        rows = db.execute(query, args).fetchall()
        return [_fila_pieza(row) for row in rows]


def resumen_backlog(tenant: str, vertical: str, hoy: str = "", horizonte_dias: int = 14,
                    bloqueo_horas: int = 48) -> dict[str, Any]:
    """Salud del backlog: conteos, días cubiertos, huecos del calendario y piezas atascadas."""
    dia = date.fromisoformat(_fecha(hoy, "hoy")) if (hoy or "").strip() else datetime.now(UTC).date()
    horizonte_dias = max(1, min(int(horizonte_dias or 14), 90))
    limite = dia + timedelta(days=horizonte_dias - 1)
    with _conexion(tenant) as db:
        conteos = {e: 0 for e in ESTADOS_PIEZA}
        for row in db.execute("SELECT estado, COUNT(*) AS n FROM piezas WHERE vertical=? GROUP BY estado", (vertical,)):
            conteos[row["estado"]] = int(row["n"])
        marcas = ",".join("?" * len(ESTADOS_PLANIFICADOS))
        fechas = [r[0] for r in db.execute(
            f"SELECT DISTINCT fecha_prevista FROM piezas WHERE vertical=? AND estado IN ({marcas}) "
            "AND fecha_prevista>=? ORDER BY fecha_prevista",
            (vertical, *ESTADOS_PLANIFICADOS, dia.isoformat()),
        ).fetchall()]
        cubiertas = set(fechas)
        huecos = [
            (dia + timedelta(days=i)).isoformat()
            for i in range(horizonte_dias)
            if (dia + timedelta(days=i)).isoformat() not in cubiertas
        ]
        corte = (datetime.now(UTC) - timedelta(hours=bloqueo_horas)).isoformat()
        terminales = ("borrador", "idea", *ESTADOS_TERMINALES)
        atascadas = [
            {"codigo": r["codigo"], "titulo": r["titulo"], "estado": r["estado"],
             "responsable": r["responsable"], "updated_at": r["updated_at"]}
            for r in db.execute(
                f"SELECT * FROM piezas WHERE vertical=? AND estado NOT IN ({','.join('?' * len(terminales))}) "
                "AND updated_at<? ORDER BY updated_at",
                (vertical, *terminales, corte),
            ).fetchall()
        ]
        return {
            "hoy": dia.isoformat(),
            "prefijo": _prefijo(db, vertical),
            "conteos": conteos,
            "ideas_listas": conteos["idea"],
            "dias_cubiertos": len(fechas),
            "fechas_cubiertas": fechas,
            "huecos": [h for h in huecos if h <= limite.isoformat()],
            "atascadas": atascadas,
        }


# ─────────────────────────── registros (calendario, compromisos, métricas…) ───────────────────────────


def _fila_registro(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["datos"] = json.loads(data["datos"])
    return data


def _obtener_registro(db: sqlite3.Connection, vertical: str, ref: str, tipo: str = "") -> sqlite3.Row | None:
    ref = (ref or "").strip()
    query = "SELECT * FROM registros WHERE vertical=? AND (id=? OR codigo=? OR clave=?)"
    args: list[Any] = [vertical, ref, ref.upper(), ref]
    if tipo:
        query += " AND tipo=?"
        args.append(tipo)
    return db.execute(query + " ORDER BY created_at LIMIT 1", args).fetchone()


def _tipo(tipo: str) -> str:
    tipo = (tipo or "").strip().lower()
    if not _TIPO_RE.match(tipo):
        raise ValueError("tipo debe ser una palabra en minúsculas (p. ej. emision, compromiso, metrica, conclusion, radar).")
    return tipo


def guardar_registro(
    tenant: str, vertical: str, tipo: str, datos_json: str = "", estado: str = "", pieza_id: str = "",
    clave: str = "", fecha: str = "", actor: str | None = None,
) -> dict[str, Any]:
    """Crea un registro; con ``clave`` es idempotente: si ya existe, fusiona datos y estado."""
    tipo = _tipo(tipo)
    datos = _objeto_json(datos_json, "datos_json")
    fecha_n = _fecha(fecha, "fecha")
    clave = (clave or "").strip() or None
    with _conexion(tenant) as db:
        pieza_ref = None
        if (pieza_id or "").strip():
            pieza = _obtener_pieza(db, vertical, pieza_id)
            if pieza is None:
                raise ValueError("La pieza no existe en este departamento.")
            pieza_ref = pieza["id"]
        now = _ahora()
        if clave:
            existente = db.execute(
                "SELECT * FROM registros WHERE vertical=? AND tipo=? AND clave=?", (vertical, tipo, clave)
            ).fetchone()
            if existente:
                nuevos = _fusionar(json.loads(existente["datos"]), datos)
                db.execute(
                    "UPDATE registros SET datos=?, estado=?, fecha=?, pieza_id=?, updated_at=? WHERE id=?",
                    (_json(nuevos), (estado or "").strip() or existente["estado"], fecha_n or existente["fecha"],
                     pieza_ref or existente["pieza_id"], now, existente["id"]),
                )
                row = db.execute("SELECT * FROM registros WHERE id=?", (existente["id"],)).fetchone()
                return {"existente": True, "registro": _fila_registro(row)}
        prefijo = PREFIJOS_REGISTRO.get(tipo, tipo[:3].upper())
        codigo = _siguiente_codigo(db, "registros", vertical, prefijo, digitos=4, tipo=tipo)
        ident = uuid.uuid4().hex
        if actor:
            datos.setdefault("registrado_por", actor)
        db.execute(
            "INSERT INTO registros(id, vertical, tipo, codigo, clave, estado, fecha, pieza_id, datos, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (ident, vertical, tipo, codigo, clave, (estado or "").strip(), fecha_n, pieza_ref, _json(datos), now, now),
        )
        row = db.execute("SELECT * FROM registros WHERE id=?", (ident,)).fetchone()
        return {"existente": False, "registro": _fila_registro(row)}


def actualizar_registro(
    tenant: str, vertical: str, registro_id: str, estado: str = "", datos_json: str = "", fecha: str = "",
    tipo: str = "",
) -> dict[str, Any]:
    datos = _objeto_json(datos_json, "datos_json")
    with _conexion(tenant) as db:
        row = _obtener_registro(db, vertical, registro_id, _tipo(tipo) if tipo else "")
        if row is None:
            raise _no_existe_recurso()
        if not datos and not (estado or "").strip() and not (fecha or "").strip():
            raise ValueError("No hay nada que cambiar.")
        db.execute(
            "UPDATE registros SET datos=?, estado=?, fecha=?, updated_at=? WHERE id=?",
            (_json(_fusionar(json.loads(row["datos"]), datos)), (estado or "").strip() or row["estado"],
             _fecha(fecha, "fecha") or row["fecha"], _ahora(), row["id"]),
        )
        return _fila_registro(db.execute("SELECT * FROM registros WHERE id=?", (row["id"],)).fetchone())


def listar_registros(
    tenant: str, vertical: str, tipo: str, estado: str = "", pieza_id: str = "", fecha_desde: str = "",
    fecha_hasta: str = "", limite: int = 100,
) -> list[dict[str, Any]]:
    tipo = _tipo(tipo)
    query = "SELECT * FROM registros WHERE vertical=? AND tipo=?"
    args: list[Any] = [vertical, tipo]
    estados = [e.strip() for e in (estado or "").split(",") if e.strip()]
    if estados:
        query += f" AND estado IN ({','.join('?' * len(estados))})"
        args.extend(estados)
    with _conexion(tenant) as db:
        if (pieza_id or "").strip():
            pieza = _obtener_pieza(db, vertical, pieza_id)
            if pieza is None:
                return []
            query += " AND pieza_id=?"
            args.append(pieza["id"])
        if (fecha_desde or "").strip():
            query += " AND fecha>=?"
            args.append(_fecha(fecha_desde, "fecha_desde"))
        if (fecha_hasta or "").strip():
            query += " AND fecha<=?"
            args.append(_fecha(fecha_hasta, "fecha_hasta"))
        query += " ORDER BY fecha IS NULL, fecha DESC, created_at DESC LIMIT ?"
        args.append(max(1, min(int(limite or 100), 500)))
        return [_fila_registro(r) for r in db.execute(query, args).fetchall()]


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
    tenant: str, vertical: str, pieza_id: str, estado: str, motivo: str = "", actor: str | None = None,
    responsable: str = "",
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
        responsable = (responsable or "").strip()
        if responsable:
            db.execute("UPDATE piezas SET responsable=? WHERE id=?", (responsable, pieza["id"]))
        if estado == "producida" and pieza["estado"] == "qa":
            # Vuelve de una revisión rechazada: se reabre la QA.
            db.execute("UPDATE piezas SET qa_ok=NULL WHERE id=?", (pieza["id"],))
        return _fila_pieza(_obtener_pieza(db, vertical, pieza["id"]))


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
        datos = json.loads(pieza["datos"])
        if not ok:
            datos["devoluciones"] = int(datos.get("devoluciones") or 0) + 1
        datos["observaciones_revision"] = (motivo or "").strip()
        db.execute("UPDATE piezas SET qa_ok=?, datos=?, updated_at=? WHERE id=? AND vertical=?",
                   (int(bool(ok)), _json(datos), now, pieza["id"], vertical))
        _registrar_proveniencia(db, pieza["id"], "qa", {"ok": bool(ok), "motivo": (motivo or "").strip()}, actor)
        return _fila_pieza(_obtener_pieza(db, vertical, pieza["id"]))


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
            "prefijo": _prefijo(db, vertical),
            "conteos": conteos,
            "cuentas": cuentas,
            "publicacion_detenida": bool(detenido),
            "motivo_detencion": detenido.get("motivo") if detenido else None,
        }
