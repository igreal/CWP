"""Backlog editorial en el MCP de contenidos (CWP 9.0): sin Google Sheets."""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from servers import contenidos_server as M


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTENIDOS_DIR", str(tmp_path))


def _llamar(tool: str, *, tenant: str = "2bajocero", dept: str = "pymes", agente: str = "DW-01", **args: Any) -> dict[str, Any]:
    ctx = {"tenant": tenant, "tenant_id": "t", "dept": dept, "agente": agente}
    return json.loads(getattr(M, tool)(cwp_ctx=json.dumps(ctx), **args))


def _ok(tool: str, **kw: Any) -> dict[str, Any]:
    r = _llamar(tool, **kw)
    assert r["ok"], r
    return r


def _alta(titulo: str = "Idea", dept: str = "pymes", **kw: Any) -> dict[str, Any]:
    return _ok("pieza_crear", dept=dept, titulo=titulo, formato="articulo", **kw)["pieza"]


@pytest.fixture
def prefijos():
    _ok("contenidos_configurar", dept="pymes", prefijo="PYM")
    _ok("contenidos_configurar", dept="buceo", prefijo="SUB")


def test_sin_prefijo_no_hay_alta():
    r = _llamar("pieza_crear", titulo="X", formato="articulo")
    assert not r["ok"] and "contenidos_configurar" in r["error"]


def test_prefijo_unico_por_empresa_e_invariable_con_piezas(prefijos):
    assert not _llamar("contenidos_configurar", dept="ahorro", prefijo="PYM")["ok"]
    _alta()
    assert not _llamar("contenidos_configurar", dept="pymes", prefijo="PYX")["ok"]
    assert _llamar("contenidos_configurar", dept="pymes", prefijo="PYM")["ok"]


def test_codigos_correlativos_por_departamento(prefijos):
    anio = datetime.now(UTC).year
    a, b = _alta("A"), _alta("B")
    c = _alta("C", dept="buceo")
    assert (a["codigo"], b["codigo"]) == (f"PYM-{anio}-0001", f"PYM-{anio}-0002")
    assert c["codigo"] == f"SUB-{anio}-0001"
    assert _ok("pieza_ver", pieza_id=a["codigo"].lower())["pieza"]["id"] == a["id"]
    assert not _llamar("pieza_ver", dept="buceo", pieza_id=a["codigo"])["ok"]


def test_borrador_actualizar_y_estado_por_codigo(prefijos):
    p = _alta("Borrador", estado="borrador", prioridad="Alta", datos_json='{"tema": "facturas", "fuente": "GSC"}')
    assert p["estado"] == "borrador" and p["prioridad"] == "alta"
    p = _ok("pieza_actualizar", pieza_id=p["codigo"], fecha_prevista="2026-11-20",
            datos_json='{"fuente": null, "notas": "ángulo"}')["pieza"]
    assert p["fecha_prevista"] == "2026-11-20"
    assert p["datos"] == {"tema": "facturas", "notas": "ángulo"}
    p = _ok("pieza_cambiar_estado", pieza_id=p["codigo"], estado="idea", responsable="DW-02")["pieza"]
    assert (p["estado"], p["responsable"]) == ("idea", "DW-02")
    tipos = [h["tipo"] for h in _ok("pieza_ver", pieza_id=p["id"])["proveniencia"]]
    assert tipos[:3] == ["alta", "actualizacion", "estado"]


def test_listar_filtros_y_orden(prefijos):
    _alta("Baja", prioridad="baja", fecha_prevista="2026-12-03")
    _alta("Alta", prioridad="alta", fecha_prevista="2026-12-05")
    _alta("Borr", estado="borrador")
    por_prio = _ok("backlog_listar", estado="idea", orden="prioridad")["piezas"]
    assert [p["titulo"] for p in por_prio] == ["Alta", "Baja"]
    por_fecha = _ok("backlog_listar", estado="idea,borrador", orden="fecha")["piezas"]
    assert [p["titulo"] for p in por_fecha] == ["Baja", "Alta", "Borr"]
    assert [p["titulo"] for p in _ok("backlog_listar", texto="alt")["piezas"]] == ["Alta"]
    assert _ok("backlog_listar", fecha_desde="2026-12-04")["piezas"][0]["titulo"] == "Alta"
    assert not _llamar("backlog_listar", orden="azar")["ok"]


def test_resumen_dias_cubiertos_y_huecos(prefijos):
    hoy = datetime.now(UTC).date()
    for i in (0, 2):
        p = _alta(f"P{i}", fecha_prevista=(hoy + timedelta(days=i)).isoformat())
        _ok("pieza_cambiar_estado", pieza_id=p["id"], estado="guion")
    _alta("Reserva")
    r = _ok("backlog_resumen", horizonte_dias=4)
    assert r["prefijo"] == "PYM" and r["ideas_listas"] == 1 and r["dias_cubiertos"] == 2
    assert r["huecos"] == [(hoy + timedelta(days=1)).isoformat(), (hoy + timedelta(days=3)).isoformat()]
    assert _ok("backlog_resumen", dept="buceo")["dias_cubiertos"] == 0


def test_devolucion_cuenta_y_reabre_qa(prefijos):
    p = _alta("Rev")
    for e in ("guion", "producida", "qa"):
        _ok("pieza_cambiar_estado", pieza_id=p["codigo"], estado=e)
    p = _ok("pieza_registrar_qa", pieza_id=p["codigo"], ok=False, motivo="Faltan fuentes")["pieza"]
    assert p["datos"]["devoluciones"] == 1 and p["qa_ok"] is False
    assert p["estado_editorial"] == "Devuelto"
    p = _ok("pieza_cambiar_estado", pieza_id=p["codigo"], estado="producida", responsable="DW-03")["pieza"]
    assert p["qa_ok"] is None and p["responsable"] == "DW-03"
    assert p["estado_editorial"] == "Pendiente de Revisión"


def test_registros_idempotentes_y_aislados(prefijos):
    p = _alta("Con emisiones")
    r1 = _ok("registro_guardar", tipo="emision", clave=f"{p['codigo']}-yt", pieza_id=p["codigo"],
             fecha="2026-12-01", estado="planificada", datos_json='{"canal": "youtube"}')
    r2 = _ok("registro_guardar", tipo="emision", clave=f"{p['codigo']}-yt", estado="programada",
             datos_json='{"id_externo": "abc"}')
    assert r2["existente"] and r2["registro"]["id"] == r1["registro"]["id"]
    assert r2["registro"]["datos"] == {"canal": "youtube", "registrado_por": "DW-01", "id_externo": "abc"}
    m = _ok("registro_guardar", tipo="compromiso", estado="Propuesta", datos_json='{"marca": "X"}')["registro"]
    assert m["codigo"].startswith(f"MAR-{datetime.now(UTC).year}-")
    _ok("registro_actualizar", registro_id=m["codigo"], estado="Aprobado")
    assert [x["estado"] for x in _ok("registro_listar", tipo="compromiso")["registros"]] == ["Aprobado"]
    assert _ok("registro_listar", tipo="emision", pieza_id=p["codigo"])["registros"][0]["estado"] == "programada"
    assert _ok("registro_listar", dept="buceo", tipo="compromiso")["registros"] == []
    assert not _llamar("registro_actualizar", dept="buceo", registro_id=m["codigo"], estado="X")["ok"]


def test_migra_bd_anterior(tmp_path):
    ruta = tmp_path / "2bajocero" / "contenidos.db"
    ruta.parent.mkdir(parents=True)
    db = sqlite3.connect(ruta)
    db.executescript("""
        CREATE TABLE series (id TEXT PRIMARY KEY, vertical TEXT NOT NULL, nombre TEXT NOT NULL,
            descripcion TEXT NOT NULL DEFAULT '', cadencia TEXT NOT NULL DEFAULT '',
            activa INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(id, vertical));
        CREATE TABLE piezas (id TEXT PRIMARY KEY, vertical TEXT NOT NULL, serie_id TEXT, titulo TEXT NOT NULL,
            formato TEXT NOT NULL, estado TEXT NOT NULL, qa_ok INTEGER, etiqueta_ia INTEGER NOT NULL DEFAULT 0,
            aprobada_por TEXT, aprobada_en TEXT, datos TEXT NOT NULL, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL, UNIQUE(id, vertical));
        INSERT INTO piezas VALUES ('old', 'pymes', NULL, 'Antigua', 'texto', 'idea', NULL, 0, NULL, NULL, '{}', 'x', 'x');
    """)
    db.commit(); db.close()
    _ok("contenidos_configurar", prefijo="PYM")
    piezas = _ok("backlog_listar")["piezas"]
    assert piezas[0]["id"] == "old" and piezas[0]["codigo"] is None
    assert _alta("Nueva")["codigo"].endswith("-0001")


def test_migra_esquema_heredado_de_2bajocero(tmp_path):
    """Esquema real encontrado en PRE (datos_json, sin qa_ok ni UNIQUE(id, vertical) en cuentas)."""
    ruta = tmp_path / "2bajocero" / "contenidos.db"
    ruta.parent.mkdir(parents=True)
    db = sqlite3.connect(ruta)
    db.executescript("""
        CREATE TABLE series( id TEXT PRIMARY KEY, vertical TEXT NOT NULL, nombre TEXT NOT NULL, descripcion TEXT DEFAULT '',
            cadencia TEXT DEFAULT '', activa INTEGER DEFAULT 1, created_at TEXT, updated_at TEXT, UNIQUE(id, vertical));
        CREATE TABLE piezas( id TEXT PRIMARY KEY, vertical TEXT NOT NULL, titulo TEXT, formato TEXT, estado TEXT DEFAULT 'idea',
            serie_id TEXT, datos_json TEXT DEFAULT '{}', created_at TEXT, updated_at TEXT, UNIQUE(id, vertical));
        CREATE TABLE cuentas( id TEXT PRIMARY KEY, vertical TEXT NOT NULL, plataforma TEXT NOT NULL, handle TEXT NOT NULL,
            estado TEXT DEFAULT 'activa', proveedor TEXT DEFAULT '', cuota_diaria INTEGER DEFAULT 0, ventana_horaria TEXT DEFAULT '',
            secreto_ref TEXT DEFAULT '', errores_consecutivos INTEGER DEFAULT 0, motivo_pausa TEXT, created_at TEXT, updated_at TEXT,
            UNIQUE(plataforma, handle));
        INSERT INTO series VALUES ('s1', 'pymes', 'Lunes en orden', '', 'semanal', 1, 'x', 'x');
        INSERT INTO piezas VALUES ('p0', 'pymes', 'Vieja', 'texto', 'idea', NULL, '{"tema": "iva"}', 'x', 'x');
        INSERT INTO cuentas VALUES ('c1', 'pymes', 'instagram', 'pymetodica', 'activa', '', 0, '', '', 0, NULL, 'x', 'x');
    """)
    db.commit(); db.close()
    _ok("contenidos_configurar", prefijo="PYM")
    assert _ok("pieza_ver", pieza_id="p0")["pieza"]["datos"] == {"tema": "iva"}
    p = _alta("Nueva", serie_id="s1", prioridad="alta")
    assert p["codigo"].startswith("PYM-") and p["serie_id"] == "s1"
    for e in ("guion", "producida", "qa"):
        _ok("pieza_cambiar_estado", pieza_id=p["codigo"], estado=e)
    _ok("pieza_registrar_qa", pieza_id=p["codigo"], ok=True, motivo="OK")
    _ok("pieza_marcar_etiqueta_ia", pieza_id=p["codigo"])
    _ok("pieza_aprobar", pieza_id=p["codigo"], aprobador="Israel")
    pub = _ok("publicacion_preparar", pieza_id=p["codigo"], cuenta_id="c1", variante_json='{"texto": "hola"}',
              publicar_en_iso="2026-12-01T10:00:00+01:00")
    assert pub["publicacion"]["cuenta_id"] == "c1"
