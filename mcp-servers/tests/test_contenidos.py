"""Herramientas MCP de contenidos: estado, publicación y aislamiento por departamento."""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from servers import contenidos_server as M


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTENIDOS_DIR", str(tmp_path))


def _llamar(
    tool: str,
    *,
    tenant: str = "acme",
    dept: str = "dept-a",
    agente: str | None = "agente-a",
    **args: Any,
) -> dict[str, Any]:
    contexto: dict[str, Any] = {"tenant": tenant, "tenant_id": "tenant-id", "dept": dept}
    if agente is not None:
        contexto["agente"] = agente
    resultado = getattr(M, tool)(cwp_ctx=json.dumps(contexto), **args)
    return json.loads(resultado)


def _prefijo(dept: str) -> str:
    return "".join(c for c in dept.upper() if c.isalpha())[:5]


def _crear_pieza(*, dept: str = "dept-a", titulo: str = "Pieza", serie_id: str = "", tenant: str = "acme") -> dict[str, Any]:
    _llamar("contenidos_configurar", tenant=tenant, dept=dept, prefijo=_prefijo(dept))
    resultado = _llamar("pieza_crear", tenant=tenant, dept=dept, titulo=titulo, formato="texto", serie_id=serie_id)
    assert resultado["ok"], resultado
    return resultado["pieza"]


def _aprobar(pieza_id: str, *, dept: str = "dept-a", variante: str = "v1") -> dict[str, Any]:
    for estado in ("guion", "producida", "qa"):
        resultado = _llamar("pieza_cambiar_estado", dept=dept, pieza_id=pieza_id, estado=estado)
        assert resultado["ok"], resultado
    resultado = _llamar("pieza_registrar_qa", dept=dept, pieza_id=pieza_id, ok=True, motivo="Revisada")
    assert resultado["ok"], resultado
    resultado = _llamar("pieza_marcar_etiqueta_ia", dept=dept, pieza_id=pieza_id)
    assert resultado["ok"], resultado
    resultado = _llamar("pieza_aprobar", dept=dept, pieza_id=pieza_id, aprobador="Editora")
    assert resultado["ok"], resultado
    return resultado["pieza"]


def _crear_cuenta(
    *, dept: str = "dept-a", handle: str = "cuenta-a", cuota_diaria: int = 0, plataforma: str = "instagram"
) -> dict[str, Any]:
    resultado = _llamar(
        "cuenta_registrar", dept=dept, plataforma=plataforma, handle=handle, cuota_diaria=cuota_diaria
    )
    assert resultado["ok"], resultado
    return resultado["cuenta"]


def _preparar(
    pieza_id: str,
    cuenta_id: str,
    variante: str,
    *,
    dept: str = "dept-a",
    fecha: str | None = None,
) -> dict[str, Any]:
    return _llamar(
        "publicacion_preparar",
        dept=dept,
        pieza_id=pieza_id,
        cuenta_id=cuenta_id,
        variante_json=variante,
        publicar_en_iso=fecha or datetime.now(UTC).isoformat(),
    )


def test_tools_exigen_empresa_y_departamento():
    for contexto in (
        {},
        {"tenant": "acme"},
        {"tenant": "acme", "dept": " "},
        {"tenant": "../acme", "dept": "dept-a"},
    ):
        resultado = json.loads(M.serie_listar(cwp_ctx=json.dumps(contexto)))
        assert resultado == {
            "ok": False,
            "error": "Esta tool necesita empresa y departamento (vertical) en el contexto",
        }


def test_dos_departamentos_no_comparten_piezas_cuentas_ni_series():
    serie = _llamar("serie_crear", nombre="Serie A")["serie"]
    pieza = _crear_pieza(titulo="Solo A", serie_id=serie["id"])
    cuenta = _crear_cuenta(handle="cuenta-compartida")

    assert _llamar("pieza_ver", dept="dept-b", pieza_id=pieza["id"])["ok"] is False
    cambio = _llamar("pieza_cambiar_estado", dept="dept-b", pieza_id=pieza["id"], estado="guion")
    assert not cambio["ok"] and "No existe" in cambio["error"]
    assert _llamar("backlog_listar", dept="dept-b")["piezas"] == []
    assert _llamar("serie_listar", dept="dept-b")["series"] == []
    assert _llamar("cuenta_listar", dept="dept-b")["cuentas"] == []
    pausa = _llamar("cuenta_pausar", dept="dept-b", cuenta_id=cuenta["id"], motivo="prueba")
    assert not pausa["ok"] and "No existe" in pausa["error"]
    destinos = _llamar("listar_destinos", dept="dept-b", pieza_id=pieza["id"])
    assert not destinos["ok"] and "No existe" in destinos["error"]

    duplicada = _llamar(
        "cuenta_registrar", dept="dept-b", plataforma="instagram", handle="cuenta-compartida"
    )
    assert not duplicada["ok"] and "No se pudo registrar" in duplicada["error"]
    cuenta_b = _crear_cuenta(dept="dept-b", handle="otra-cuenta")
    pieza_b = _crear_pieza(dept="dept-b", titulo="Solo B")
    destinos_a = _llamar("listar_destinos", pieza_id=pieza["id"])
    destinos_b = _llamar("listar_destinos", dept="dept-b", pieza_id=pieza_b["id"])
    assert [d["id"] for d in destinos_a["destinos"]] == [cuenta["id"]]
    assert [d["id"] for d in destinos_b["destinos"]] == [cuenta_b["id"]]
    _aprobar(pieza["id"])
    publicacion = _preparar(pieza["id"], cuenta["id"], '{"texto":"solo-a"}')
    assert publicacion["ok"]
    assert _llamar("publicacion_listar", dept="dept-b")["publicaciones"] == []


def test_maquina_de_estados_qa_fallida_proveniencia_y_descartes():
    pieza = _crear_pieza()
    salto = _llamar("pieza_cambiar_estado", pieza_id=pieza["id"], estado="producida")
    assert not salto["ok"] and "guion" in salto["error"]
    for estado in ("guion", "producida", "qa"):
        assert _llamar("pieza_cambiar_estado", pieza_id=pieza["id"], estado=estado)["ok"]
    assert _llamar(
        "pieza_registrar_qa", pieza_id=pieza["id"], ok=False, motivo="Falta una revisión"
    )["ok"]
    devuelta = _llamar("pieza_cambiar_estado", pieza_id=pieza["id"], estado="producida")
    assert devuelta["ok"] and devuelta["pieza"]["estado"] == "producida"
    for estado in ("qa",):
        assert _llamar("pieza_cambiar_estado", pieza_id=pieza["id"], estado=estado)["ok"]
    assert _llamar("pieza_registrar_qa", pieza_id=pieza["id"], ok=True, motivo="Correcta")["ok"]
    assert _llamar("pieza_marcar_etiqueta_ia", pieza_id=pieza["id"])["ok"]
    assert _llamar("pieza_aprobar", pieza_id=pieza["id"], aprobador="Editora")["ok"]
    cuenta = _crear_cuenta()
    programada = _preparar(pieza["id"], cuenta["id"], '{"texto":"texto original"}')
    assert programada["ok"] and programada["publicacion"]["estado"] == "preparada"
    salida = _llamar(
        "publicacion_registrar_resultado",
        publicacion_id=programada["publicacion"]["id"],
        ok=True,
        id_plataforma="post-1",
    )
    assert salida["ok"]
    publicada = _llamar("pieza_ver", pieza_id=pieza["id"])["pieza"]
    assert publicada["estado"] == "publicada"
    no_descarta_publicada = _llamar(
        "pieza_cambiar_estado", pieza_id=pieza["id"], estado="descartada"
    )
    assert not no_descarta_publicada["ok"]
    medida = _llamar("pieza_cambiar_estado", pieza_id=pieza["id"], estado="medida")
    assert medida["ok"] and medida["pieza"]["estado"] == "medida"
    no_descarta_medida = _llamar("pieza_cambiar_estado", pieza_id=pieza["id"], estado="descartada")
    assert not no_descarta_medida["ok"]

    descartable = _crear_pieza(titulo="Descartable")
    descarte = _llamar(
        "pieza_cambiar_estado", pieza_id=descartable["id"], estado="descartada", motivo="No encaja"
    )
    assert descarte["ok"] and descarte["pieza"]["estado"] == "descartada"
    no_sale_de_descarte = _llamar("pieza_cambiar_estado", pieza_id=descartable["id"], estado="idea")
    assert not no_sale_de_descarte["ok"]
    manual = _llamar(
        "pieza_registrar_proveniencia",
        pieza_id=pieza["id"],
        tipo="prompt",
        detalle_json='{"modelo":"modelo-prueba","version":"1"}',
    )
    assert manual["ok"] and manual["proveniencia"]["tipo"] == "prompt"

    detalle = _llamar("pieza_ver", pieza_id=pieza["id"])
    cambios = [p for p in detalle["proveniencia"] if p["tipo"] == "estado"]
    assert len(cambios) >= 7
    assert all(p["actor"] == "agente-a" for p in cambios)
    assert any(p["detalle"] == {"desde": "qa", "hasta": "producida"} for p in cambios)


def test_aprobar_exige_qa_correcta_y_etiqueta_ia():
    pieza = _crear_pieza()
    for estado in ("guion", "producida", "qa"):
        assert _llamar("pieza_cambiar_estado", pieza_id=pieza["id"], estado=estado)["ok"]
    sin_qa = _llamar("pieza_aprobar", pieza_id=pieza["id"], aprobador="Editora")
    assert not sin_qa["ok"] and "QA" in sin_qa["error"]
    assert _llamar("pieza_registrar_qa", pieza_id=pieza["id"], ok=False, motivo="Rehacer")["ok"]
    qa_fallida = _llamar("pieza_aprobar", pieza_id=pieza["id"], aprobador="Editora")
    assert not qa_fallida["ok"] and "QA" in qa_fallida["error"]
    assert _llamar("pieza_cambiar_estado", pieza_id=pieza["id"], estado="producida")["ok"]
    assert _llamar("pieza_cambiar_estado", pieza_id=pieza["id"], estado="qa")["ok"]
    assert _llamar("pieza_registrar_qa", pieza_id=pieza["id"], ok=True, motivo="Correcta")["ok"]
    sin_etiqueta = _llamar("pieza_aprobar", pieza_id=pieza["id"], aprobador="Editora")
    assert not sin_etiqueta["ok"] and "etiqueta" in sin_etiqueta["error"]
    assert _llamar("pieza_marcar_etiqueta_ia", pieza_id=pieza["id"])["ok"]
    aprobada = _llamar("pieza_aprobar", pieza_id=pieza["id"], aprobador="Editora")
    assert aprobada["ok"] and aprobada["pieza"]["aprobada_por"] == "Editora"


def test_preparar_devuelve_bloqueos_de_aprobacion_cuenta_y_cuota():
    cuenta = _crear_cuenta(cuota_diaria=1)
    sin_aprobar = _crear_pieza()
    bloqueo = _preparar(sin_aprobar["id"], cuenta["id"], '{"texto":"sin aprobación"}')
    assert not bloqueo["ok"] and bloqueo["bloqueo"] == "aprobacion"

    pieza = _crear_pieza(titulo="Primera")
    _aprobar(pieza["id"])
    _llamar("cuenta_pausar", cuenta_id=cuenta["id"], motivo="Pausa manual")
    inactiva = _preparar(pieza["id"], cuenta["id"], '{"texto":"inactiva"}')
    assert not inactiva["ok"] and inactiva["bloqueo"] == "cuenta_inactiva"
    _llamar("cuenta_reanudar", cuenta_id=cuenta["id"])

    primera = _preparar(pieza["id"], cuenta["id"], '{"texto":"primera"}')
    assert primera["ok"] and primera["existente"] is False
    ident = primera["publicacion"]["id"]
    repetida_misma = _preparar(pieza["id"], cuenta["id"], '{"texto":"cambia"}')
    assert repetida_misma["ok"] and repetida_misma["existente"] is True
    assert repetida_misma["publicacion"]["id"] == ident
    assert repetida_misma["publicacion"]["variante"] == {"texto": "primera"}

    segunda = _crear_pieza(titulo="Segunda")
    _aprobar(segunda["id"])
    destinos = _llamar("listar_destinos", pieza_id=segunda["id"])
    assert all(destino["id"] != cuenta["id"] for destino in destinos["destinos"])
    cuota = _preparar(segunda["id"], cuenta["id"], '{"texto":"segunda"}')
    assert not cuota["ok"] and cuota["bloqueo"] == "cuota"


def test_publicacion_en_error_consumen_cuota():
    cuenta = _crear_cuenta(handle="perfil-error", cuota_diaria=1)
    primera = _crear_pieza(titulo="Falla")
    _aprobar(primera["id"])
    preparacion = _preparar(primera["id"], cuenta["id"], '{"texto":"con-error"}')
    assert preparacion["ok"]
    fallo = _llamar(
        "publicacion_registrar_resultado",
        publicacion_id=preparacion["publicacion"]["id"],
        ok=False,
        error="Error temporal",
    )
    assert fallo["publicacion"]["estado"] == "error"

    segunda = _crear_pieza(titulo="Debe esperar")
    _aprobar(segunda["id"])
    cuota = _preparar(segunda["id"], cuenta["id"], '{"texto":"espera"}')
    assert not cuota["ok"] and cuota["bloqueo"] == "cuota"
    destinos = _llamar("listar_destinos", pieza_id=segunda["id"])
    assert all(destino["id"] != cuenta["id"] for destino in destinos["destinos"])


def test_publicacion_bloqueada_no_consumen_cuota():
    cuenta = _crear_cuenta(handle="perfil-bloqueado", cuota_diaria=1)
    primera = _crear_pieza(titulo="Identidad incorrecta")
    _aprobar(primera["id"])
    preparacion = _preparar(primera["id"], cuenta["id"], '{"texto":"bloqueada"}')
    assert preparacion["ok"]
    bloqueada = _llamar(
        "publicacion_verificar_identidad",
        publicacion_id=preparacion["publicacion"]["id"],
        handle_observado="otra-cuenta",
    )
    assert not bloqueada["ok"] and bloqueada["bloqueo"] == "identidad"

    segunda = _crear_pieza(titulo="Puede prepararse")
    _aprobar(segunda["id"])
    destinos = _llamar("listar_destinos", pieza_id=segunda["id"])
    assert [destino["id"] for destino in destinos["destinos"]] == [cuenta["id"]]
    preparacion_siguiente = _preparar(segunda["id"], cuenta["id"], '{"texto":"siguiente"}')
    assert preparacion_siguiente["ok"] and preparacion_siguiente["existente"] is False


def test_variante_repetida_normaliza_mayusculas_y_espacios():
    cuenta_a = _crear_cuenta(handle="perfil-a")
    cuenta_b = _crear_cuenta(dept="dept-a", handle="perfil-b", plataforma="facebook")
    pieza_a, pieza_b = _crear_pieza(titulo="A"), _crear_pieza(titulo="B")
    _aprobar(pieza_a["id"])
    _aprobar(pieza_b["id"])
    primera = _preparar(
        pieza_a["id"], cuenta_a["id"], '{"texto":" HOLA\\n   Mundo  "}'
    )
    assert primera["ok"]
    repetida = _preparar(pieza_b["id"], cuenta_b["id"], '{"texto":"hola mundo"}')
    assert not repetida["ok"] and repetida["bloqueo"] == "variante_repetida"


def test_publicacion_preparar_trata_cuenta_de_otra_vertical_como_inexistente():
    pieza = _crear_pieza()
    cuenta_b = _crear_cuenta(dept="dept-b", handle="perfil-b")
    bloqueo = _preparar(pieza["id"], cuenta_b["id"], '{"texto":"variante"}')
    assert not bloqueo["ok"] and bloqueo["bloqueo"] == "vertical"
    assert "no existe en este departamento" in bloqueo["motivo"]


def test_identidad_bloquea_mismatch_y_acepta_arroba_y_mayusculas():
    cuenta = _crear_cuenta(handle="@Handle")
    pieza_ok, pieza_no = _crear_pieza(titulo="Coincide"), _crear_pieza(titulo="No coincide")
    _aprobar(pieza_ok["id"])
    _aprobar(pieza_no["id"])
    coincide = _preparar(pieza_ok["id"], cuenta["id"], '{"texto":"identidad-ok"}')
    verificado = _llamar(
        "publicacion_verificar_identidad",
        publicacion_id=coincide["publicacion"]["id"],
        handle_observado="@handle",
    )
    assert verificado["ok"] and verificado["identidad_verificada"]

    mismatch = _preparar(pieza_no["id"], cuenta["id"], '{"texto":"identidad-no"}')
    bloqueada = _llamar(
        "publicacion_verificar_identidad",
        publicacion_id=mismatch["publicacion"]["id"],
        handle_observado="otra-cuenta",
    )
    assert not bloqueada["ok"] and bloqueada["bloqueo"] == "identidad"
    publicada = _llamar(
        "publicacion_listar", estado="bloqueada", cuenta_id=cuenta["id"]
    )["publicaciones"]
    assert [p["id"] for p in publicada] == [mismatch["publicacion"]["id"]]
    resultado = _llamar(
        "publicacion_registrar_resultado",
        publicacion_id=mismatch["publicacion"]["id"],
        ok=True,
        id_plataforma="no-debe-publicar",
    )
    assert not resultado["ok"] and "bloqueada" in resultado["error"]


def test_fallos_pausan_cuenta_exito_reinicia_racha_y_reintento_reusa_fila():
    cuenta = _crear_cuenta(handle="perfil-reintentos")
    primera = _crear_pieza(titulo="Reintento")
    _aprobar(primera["id"])
    preparacion = _preparar(primera["id"], cuenta["id"], '{"texto":"reintento"}')
    ident = preparacion["publicacion"]["id"]
    fallo = _llamar(
        "publicacion_registrar_resultado", publicacion_id=ident, ok=False, error="Error temporal"
    )
    assert fallo["publicacion"]["intentos"] == 1
    reintento = _preparar(primera["id"], cuenta["id"], '{"texto":"otra variante"}')
    assert reintento["existente"] and reintento["publicacion"]["id"] == ident
    assert reintento["publicacion"]["estado"] == "error"
    exito = _llamar(
        "publicacion_registrar_resultado",
        publicacion_id=ident,
        ok=True,
        id_plataforma="post-reintento",
    )
    assert exito["cuenta"]["errores_consecutivos"] == 0

    segunda = _crear_pieza(titulo="Tres fallos")
    _aprobar(segunda["id"])
    otra = _preparar(segunda["id"], cuenta["id"], '{"texto":"tres-fallos"}')
    for intento in range(3):
        fallida = _llamar(
            "publicacion_registrar_resultado",
            publicacion_id=otra["publicacion"]["id"],
            ok=False,
            error=f"Fallo {intento + 1}",
        )
    assert fallida["cuenta"]["errores_consecutivos"] == 3
    assert fallida["cuenta"]["estado"] == "pausada"
    assert fallida["cuenta"]["motivo_pausa"] == "3 errores consecutivos en publicaciones"
    reanudada = _llamar("cuenta_reanudar", cuenta_id=cuenta["id"])
    assert reanudada["cuenta"]["estado"] == "activa"
    assert reanudada["cuenta"]["errores_consecutivos"] == 0


def test_interruptor_global_detiene_destinos_y_preparacion_hasta_reanudar():
    pieza = _crear_pieza()
    _aprobar(pieza["id"])
    cuenta = _crear_cuenta()
    detenido = _llamar("publicacion_detener_todo", motivo="Revisión de seguridad")
    assert detenido["publicacion_detenida"]
    destinos_a = _llamar("listar_destinos", pieza_id=pieza["id"])
    destinos_b = _llamar("listar_destinos", dept="dept-b", pieza_id=_crear_pieza(dept="dept-b")["id"])
    assert destinos_a["destinos"] == [] and destinos_a["publicacion_detenida"]
    assert destinos_b["destinos"] == [] and destinos_b["publicacion_detenida"]
    bloqueo = _preparar(pieza["id"], cuenta["id"], '{"texto":"detenida"}')
    assert not bloqueo["ok"] and bloqueo["bloqueo"] == "detenido"

    reanudado = _llamar("publicacion_reanudar_todo", dept="dept-b")
    assert not reanudado["publicacion_detenida"]
    destinos = _llamar("listar_destinos", pieza_id=pieza["id"])
    assert [destino["id"] for destino in destinos["destinos"]] == [cuenta["id"]]
    assert _preparar(pieza["id"], cuenta["id"], '{"texto":"reanudar"}')["ok"]
    estado = _llamar("contenidos_estado")
    assert estado["publicacion_detenida"] is False and estado["cuentas"] == 1


def test_series_exigen_que_la_pieza_pertenezca_a_la_misma_vertical():
    serie_b = _llamar("serie_crear", dept="dept-b", nombre="Serie B")["serie"]
    pieza = M.pieza_crear(
        titulo="Pieza A",
        formato="texto",
        serie_id=serie_b["id"],
        cwp_ctx=json.dumps({"tenant": "acme", "dept": "dept-a"}),
    )
    assert not json.loads(pieza)["ok"]
