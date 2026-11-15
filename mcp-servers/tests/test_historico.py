"""Histórico del sistema de publicación: almacén, vínculo con piezas, aislamiento y lanzador."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from servers import contenidos_server as M  # noqa: E402
from shared import historico as H  # noqa: E402
from shared import historico_sync as HS  # noqa: E402
from shared import subacuatico as S  # noqa: E402
from shared import tenant_ctx  # noqa: E402


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTENIDOS_DIR", str(tmp_path / "contenidos"))
    monkeypatch.setenv("SUBACUATICO_DIR", str(tmp_path / "sub"))


def _ctx(tenant: str = "acme", dept: str = "dept-a") -> str:
    return json.dumps({"tenant": tenant, "tenant_id": "t", "dept": dept, "agente": "dw-06"})


def _llamar(tool: str, dept: str = "dept-a", **args: Any) -> dict[str, Any]:
    return json.loads(getattr(M, tool)(cwp_ctx=_ctx(dept=dept), **args))


def _pieza(dept: str = "dept-a", titulo: str = "Guía completa de buceo en Tenerife") -> str:
    _llamar("contenidos_configurar", dept=dept, prefijo="SUB")
    r = _llamar("pieza_crear", dept=dept, titulo=titulo, formato="articulo")
    assert r["ok"], r
    return r["pieza"]["codigo"]


def _pub(ide: str, **kw: Any) -> dict[str, Any]:
    return {"id_externo": ide, "titulo": kw.pop("titulo", f"Pub {ide}"), "estado": kw.pop("estado", "publicada"),
            "publicado_en": kw.pop("publicado_en", "2026-11-01T10:00:00+00:00"), **kw}


def test_guardar_actualizar_y_metricas_diarias():
    with H.conexion("acme") as db:
        assert H.guardar_publicacion(db, "dept-a", "instagram", _pub("1", metricas={"vistas": 10}))
        assert not H.guardar_publicacion(db, "dept-a", "instagram", _pub("1", metricas={"vistas": 25}))
        filas = db.execute("SELECT metricas FROM hist_metricas").fetchall()
    assert len(filas) == 1 and json.loads(filas[0][0])["vistas"] == 25  # mismo día → se sobrescribe
    r = _llamar("historico_listar", plataforma="instagram")
    assert r["total"] == 1 and r["publicaciones"][0]["metricas"]["vistas"] == 25


def test_aislamiento_por_departamento():
    with H.conexion("acme") as db:
        H.guardar_publicacion(db, "dept-a", "youtube", _pub("v1"))
        H.guardar_publicacion(db, "dept-b", "youtube", _pub("v2"))
    assert [p["id_externo"] for p in _llamar("historico_listar", dept="dept-a")["publicaciones"]] == ["v1"]
    assert [p["id_externo"] for p in _llamar("historico_listar", dept="dept-b")["publicaciones"]] == ["v2"]


def test_vinculo_por_codigo_titulo_y_manual():
    codigo = _pieza()
    otra = _pieza(titulo="Escarpines de neopreno o látex")
    with H.conexion("acme") as db:
        H.guardar_publicacion(db, "dept-a", "instagram", _pub("a", texto=f"Reel nuevo [{codigo}] #buceo"))
        H.guardar_publicacion(db, "dept-a", "wordpress", _pub("b", titulo="Guía completa de buceo en Tenerife"))
        H.guardar_publicacion(db, "dept-a", "tiktok", _pub("c", titulo="Algo sin relación con nada"))
        res = H.vincular_piezas(db, "dept-a")
    assert res == {"vinculadas": 2, "pendientes": 1}
    assert _llamar("historico_listar", pieza=codigo)["total"] == 2
    assert _llamar("historico_listar", sin_pieza=True)["total"] == 1
    assert _llamar("historico_vincular", plataforma="tiktok", id_externo="c", pieza=otra)["ok"]
    with H.conexion("acme") as db:
        H.vincular_piezas(db, "dept-a")  # no pisa el manual
        v = db.execute("SELECT pieza_codigo, vinculo FROM hist_publicaciones WHERE id_externo='c'").fetchone()
    assert (v[0], v[1]) == (otra, "manual")


def test_comentarios_respondidos_por_la_cuenta():
    with H.conexion("acme") as db:
        H.guardar_publicacion(db, "dept-a", "instagram", _pub("m1"))
        H.guardar_comentario(db, "dept-a", "instagram", {"id_externo": "c1", "publicacion_id": "m1", "autor": "ana"})
        H.guardar_comentario(db, "dept-a", "instagram", {"id_externo": "c2", "publicacion_id": "m1", "autor": "luis"})
        H.guardar_comentario(db, "dept-a", "instagram", {"id_externo": "r1", "publicacion_id": "m1", "padre": "c1",
                                                         "autor": "@Subacuatico"})
        H.guardar_comentario(db, "dept-a", "instagram", {"id_externo": "r2", "publicacion_id": "m1", "padre": "c2",
                                                         "autor": "pepe"})
        assert H.marcar_respondidos(db, "dept-a", "instagram", "subacuatico") == 1
    pend = _llamar("historico_comentarios", plataforma="instagram")
    assert [c["id_externo"] for c in pend["comentarios"]] == ["c2"]
    detalle = _llamar("historico_ver", plataforma="instagram", id_externo="m1")
    assert len(detalle["comentarios"]) == 4


def test_lanzar_sincronizacion_en_segundo_plano_y_resumen():
    codigo = _pieza()

    def recorrer(esc: HS.Escritor, progreso: Any, desde: Any) -> dict[str, Any]:
        assert tenant_ctx.department_id() == "dept-a"  # el contexto llega al hilo
        assert desde is None  # primera vez → completa
        for i in range(120):
            esc.publicacion(_pub(f"p{i}", texto=f"[{codigo}]" if i == 0 else "", metricas={"vistas": i}))
        esc.comentario({"id_externo": "k1", "publicacion_id": "p1", "autor": "x"})
        return {"extra": 1}

    tok = tenant_ctx._ctx.set(json.loads(_ctx()))  # noqa: SLF001
    try:
        r = HS.lanzar("tiktok", False, recorrer)
    finally:
        tenant_ctx._ctx.reset(tok)  # noqa: SLF001
    assert r["ok"] and r["modo"] == "completa"
    for _ in range(50):
        t = S.leer_trabajo(r["trabajo"]["id"])
        if t["estado"] != "en_curso":
            break
        time.sleep(0.1)
    assert t["estado"] == "terminado", t
    assert t["resultado"]["publicaciones"] == 120 and t["resultado"]["vinculo_piezas"]["vinculadas"] == 1
    est = {s["plataforma"]: s for s in _llamar("historico_estado")["sync"]}
    assert est["tiktok"]["estado"] == "ok" and est["tiktok"]["ultima_completa"]
    assert est["youtube"]["estado"] == "nunca"
    res = _llamar("historico_resumen")["plataformas"]
    assert res["tiktok"]["total"] == 120 and res["tiktok"]["comentarios_sin_responder"] == 1
    assert res["wordpress"] == {"sincronizada": False}
    top = _llamar("historico_listar", plataforma="tiktok", orden="vistas", limite=1)["publicaciones"][0]
    assert top["id_externo"] == "p119"

    # La siguiente es incremental, con fecha de corte.
    vistos: list[Any] = []
    tok = tenant_ctx._ctx.set(json.loads(_ctx()))  # noqa: SLF001
    try:
        r2 = HS.lanzar("tiktok", False, lambda esc, prog, desde: vistos.append(desde) or {})
    finally:
        tenant_ctx._ctx.reset(tok)  # noqa: SLF001
    assert r2["modo"] == "incremental"
    for _ in range(50):
        if S.leer_trabajo(r2["trabajo"]["id"])["estado"] != "en_curso":
            break
        time.sleep(0.1)
    assert vistos and vistos[0] is not None


def test_error_conserva_lo_descargado():
    def recorrer(esc: HS.Escritor, progreso: Any, desde: Any) -> None:
        esc.publicacion(_pub("ok1"))
        raise RuntimeError("API caída")

    tok = tenant_ctx._ctx.set(json.loads(_ctx()))  # noqa: SLF001
    try:
        r = HS.lanzar("youtube", True, recorrer)
    finally:
        tenant_ctx._ctx.reset(tok)  # noqa: SLF001
    for _ in range(50):
        t = S.leer_trabajo(r["trabajo"]["id"])
        if t["estado"] != "en_curso":
            break
        time.sleep(0.1)
    assert t["estado"] == "error" and "API caída" in t["error"]
    assert _llamar("historico_listar", plataforma="youtube")["total"] == 1
    est = {s["plataforma"]: s for s in _llamar("historico_estado")["sync"]}
    assert est["youtube"]["estado"] == "error" and not est["youtube"]["ultima_completa"]


def test_sin_contexto_falla_claro():
    with pytest.raises(RuntimeError, match="empresa y departamento"):
        HS.lanzar("youtube", True, lambda *a: {})
