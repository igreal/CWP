#!/usr/bin/env python3
"""MCP de contenidos con aislamiento por empresa y departamento."""
from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP
from shared import contenidos as C
from shared import tenant_ctx
from shared.tenant_ctx import tenant_tool

mcp = FastMCP(
    "Contenidos",
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("MCP_CONTENIDOS_PORT", "8128")),
)

_ERROR_CONTEXTO = "Esta tool necesita empresa y departamento (vertical) en el contexto"


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _err(error: Exception | str) -> str:
    return _json({"ok": False, "error": str(error)})


def _ejecutar(operacion: Callable[[str, str], Any]) -> str:
    tenant = tenant_ctx.tenant_slug()
    departamento = tenant_ctx.department_id()
    if not tenant or not departamento:
        return _err(_ERROR_CONTEXTO)
    try:
        resultado = operacion(tenant, departamento)
        if isinstance(resultado, dict) and "ok" in resultado:
            return _json(resultado)
        if isinstance(resultado, dict):
            return _json({"ok": True, **resultado})
        return _json({"ok": True, "resultado": resultado})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


def _actor() -> str | None:
    actor = tenant_ctx.field("agente")
    return actor.strip() if actor and actor.strip() else None


def _id(tenant: str, dept: str, pieza: str) -> str:
    """Admite el id interno o el código legible de la pieza (p. ej. PYM-2026-0007)."""
    return C.resolver_pieza_id(tenant, dept, pieza)


@mcp.tool(name="contenidos_configurar")
@tenant_tool
def contenidos_configurar(prefijo: str) -> str:
    """Fija el prefijo de los códigos de pieza del departamento (2-5 letras, p. ej. PYM → PYM-2026-0001).
    Se toma de KB-MARCA («Prefijo de piezas»). No se puede cambiar cuando ya hay piezas con código."""
    return _ejecutar(lambda tenant, dept: C.configurar(tenant, dept, prefijo, _actor()))


@mcp.tool(name="serie_crear")
@tenant_tool
def serie_crear(nombre: str, descripcion: str = "", cadencia: str = "") -> str:
    """Crea una serie de contenidos en el departamento actual."""
    return _ejecutar(
        lambda tenant, dept: {"serie": C.crear_serie(tenant, dept, nombre, descripcion, cadencia)}
    )


@mcp.tool(name="serie_listar")
@tenant_tool
def serie_listar() -> str:
    """Lista las series del departamento actual."""
    return _ejecutar(lambda tenant, dept: {"series": C.listar_series(tenant, dept)})


@mcp.tool(name="pieza_crear")
@tenant_tool
def pieza_crear(
    titulo: str,
    formato: str,
    serie_id: str = "",
    datos_json: str = "",
    estado: str = "idea",
    prioridad: str = "",
    fecha_prevista: str = "",
    responsable: str = "",
) -> str:
    """Da de alta una pieza en el backlog del departamento con código legible <PREFIJO>-AAAA-nnnn.
    estado: idea (lista para planificar) o borrador (le falta maduración). prioridad: alta|media|baja.
    fecha_prevista: AAAA-MM-DD. responsable: DW-nn o HUM-nn que la tiene ahora.
    datos_json: resto de campos editoriales (tema, categoria, palabra_clave, intencion, afiliacion,
    programas, fuente, notas…)."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.crear_pieza(
                tenant, dept, titulo, formato, serie_id, datos_json, estado, prioridad,
                fecha_prevista, responsable, _actor(),
            )
        }
    )


@mcp.tool(name="pieza_actualizar")
@tenant_tool
def pieza_actualizar(
    pieza_id: str,
    titulo: str = "",
    formato: str = "",
    serie_id: str = "",
    prioridad: str = "",
    fecha_prevista: str = "",
    responsable: str = "",
    datos_json: str = "",
) -> str:
    """Cambia campos de una pieza sin tocar su estado (vacío = sin cambio; fecha_prevista «-» la quita).
    datos_json se fusiona con los datos actuales; una clave con null se borra."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.actualizar_pieza(
                tenant, dept, _id(tenant, dept, pieza_id), titulo, formato, serie_id, prioridad,
                fecha_prevista, responsable, datos_json, _actor(),
            )
        }
    )


@mcp.tool(name="pieza_ver")
@tenant_tool
def pieza_ver(pieza_id: str) -> str:
    """Consulta una pieza, su proveniencia y sus publicaciones."""
    return _ejecutar(lambda tenant, dept: C.ver_pieza(tenant, dept, _id(tenant, dept, pieza_id)))


@mcp.tool(name="backlog_listar")
@tenant_tool
def backlog_listar(
    estado: str = "",
    serie_id: str = "",
    limite: int = 50,
    prioridad: str = "",
    responsable: str = "",
    fecha_desde: str = "",
    fecha_hasta: str = "",
    texto: str = "",
    orden: str = "reciente",
) -> str:
    """Consulta el backlog del departamento. estado admite varios separados por comas
    (borrador, idea, guion, producida, qa, aprobada, programada, publicada, medida, descartada).
    Filtros por prioridad, responsable, rango de fecha_prevista y texto (título, código o datos).
    orden: reciente | prioridad | fecha | actualizacion."""
    return _ejecutar(
        lambda tenant, dept: {
            "piezas": C.listar_piezas(
                tenant, dept, estado, serie_id, limite, prioridad, responsable, fecha_desde,
                fecha_hasta, texto, orden,
            )
        }
    )


@mcp.tool(name="backlog_resumen")
@tenant_tool
def backlog_resumen(hoy: str = "", horizonte_dias: int = 14) -> str:
    """Salud del backlog: piezas por estado, ideas listas, días cubiertos con fecha prevista,
    huecos del calendario en el horizonte y piezas atascadas más de 48 h."""
    return _ejecutar(lambda tenant, dept: C.resumen_backlog(tenant, dept, hoy, horizonte_dias))


@mcp.tool(name="pieza_cambiar_estado")
@tenant_tool
def pieza_cambiar_estado(pieza_id: str, estado: str, motivo: str = "", responsable: str = "") -> str:
    """Avanza una pieza un estado permitido o la descarta. Indica el nuevo responsable (DW-nn/HUM-nn)."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.cambiar_estado(
                tenant, dept, _id(tenant, dept, pieza_id), estado, motivo, _actor(), responsable
            )
        }
    )


@mcp.tool(name="pieza_registrar_qa")
@tenant_tool
def pieza_registrar_qa(pieza_id: str, ok: bool, motivo: str) -> str:
    """Registra el resultado de QA de una pieza en estado qa."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.registrar_qa(tenant, dept, _id(tenant, dept, pieza_id), ok, motivo, _actor())
        }
    )


@mcp.tool(name="pieza_marcar_etiqueta_ia")
@tenant_tool
def pieza_marcar_etiqueta_ia(pieza_id: str) -> str:
    """Marca que la pieza lleva la etiqueta de contenido generado con IA."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.marcar_etiqueta_ia(tenant, dept, _id(tenant, dept, pieza_id), _actor())
        }
    )


@mcp.tool(name="pieza_aprobar")
@tenant_tool
def pieza_aprobar(pieza_id: str, aprobador: str) -> str:
    """Aprueba una pieza que superó QA y tiene la etiqueta de IA."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.aprobar_pieza(tenant, dept, _id(tenant, dept, pieza_id), aprobador, _actor())
        }
    )


@mcp.tool(name="pieza_registrar_proveniencia")
@tenant_tool
def pieza_registrar_proveniencia(pieza_id: str, tipo: str, detalle_json: str) -> str:
    """Añade una entrada de proveniencia, por ejemplo prompt, recurso o modelo."""
    return _ejecutar(
        lambda tenant, dept: {
            "proveniencia": C.registrar_proveniencia(
                tenant, dept, _id(tenant, dept, pieza_id), tipo, detalle_json, _actor()
            )
        }
    )


@mcp.tool(name="cuenta_registrar")
@tenant_tool
def cuenta_registrar(
    plataforma: str,
    handle: str,
    proveedor: str = "",
    cuota_diaria: int = 0,
    ventana_horaria: str = "",
    secreto_ref: str = "",
) -> str:
    """Registra una cuenta de publicación en el departamento actual."""
    return _ejecutar(
        lambda tenant, dept: {
            "cuenta": C.registrar_cuenta(
                tenant, dept, plataforma, handle, proveedor, cuota_diaria, ventana_horaria, secreto_ref
            )
        }
    )


@mcp.tool(name="cuenta_listar")
@tenant_tool
def cuenta_listar() -> str:
    """Lista las cuentas del departamento actual."""
    return _ejecutar(lambda tenant, dept: {"cuentas": C.listar_cuentas(tenant, dept)})


@mcp.tool(name="cuenta_pausar")
@tenant_tool
def cuenta_pausar(cuenta_id: str, motivo: str) -> str:
    """Pausa una cuenta del departamento actual."""
    return _ejecutar(
        lambda tenant, dept: {"cuenta": C.pausar_cuenta(tenant, dept, cuenta_id, motivo)}
    )


@mcp.tool(name="cuenta_reanudar")
@tenant_tool
def cuenta_reanudar(cuenta_id: str) -> str:
    """Reanuda una cuenta y limpia su racha de errores."""
    return _ejecutar(
        lambda tenant, dept: {"cuenta": C.reanudar_cuenta(tenant, dept, cuenta_id)}
    )


@mcp.tool(name="publicacion_detener_todo")
@tenant_tool
def publicacion_detener_todo(motivo: str) -> str:
    """Activa el interruptor global de publicación de la empresa."""
    return _ejecutar(
        lambda tenant, _dept: C.detener_publicacion(tenant, motivo, _actor())
    )


@mcp.tool(name="publicacion_reanudar_todo")
@tenant_tool
def publicacion_reanudar_todo() -> str:
    """Desactiva el interruptor global de publicación de la empresa."""
    return _ejecutar(lambda tenant, _dept: C.reanudar_publicacion(tenant))


@mcp.tool(name="listar_destinos")
@tenant_tool
def listar_destinos(pieza_id: str, plataforma: str = "") -> str:
    """Lista las cuentas activas del departamento que aún tienen cuota disponible."""
    return _ejecutar(
        lambda tenant, dept: C.listar_destinos(tenant, dept, _id(tenant, dept, pieza_id), plataforma)
    )


@mcp.tool(name="publicacion_preparar")
@tenant_tool
def publicacion_preparar(
    pieza_id: str, cuenta_id: str, variante_json: str, publicar_en_iso: str
) -> str:
    """Prepara una publicación sin llamar a la API de la plataforma."""
    return _ejecutar(
        lambda tenant, dept: C.preparar_publicacion(
            tenant, dept, _id(tenant, dept, pieza_id), cuenta_id, variante_json, publicar_en_iso, _actor()
        )
    )


@mcp.tool(name="publicacion_verificar_identidad")
@tenant_tool
def publicacion_verificar_identidad(publicacion_id: str, handle_observado: str) -> str:
    """Comprueba que la cuenta observada coincide con el destino registrado."""
    return _ejecutar(
        lambda tenant, dept: C.verificar_identidad(
            tenant, dept, publicacion_id, handle_observado, _actor()
        )
    )


@mcp.tool(name="publicacion_registrar_resultado")
@tenant_tool
def publicacion_registrar_resultado(
    publicacion_id: str, ok: bool, id_plataforma: str = "", error: str = ""
) -> str:
    """Registra el resultado informado por un adaptador de publicación."""
    return _ejecutar(
        lambda tenant, dept: C.registrar_resultado(
            tenant, dept, publicacion_id, ok, id_plataforma, error, _actor()
        )
    )


@mcp.tool(name="publicacion_listar")
@tenant_tool
def publicacion_listar(estado: str = "", cuenta_id: str = "", limite: int = 50) -> str:
    """Lista las publicaciones del departamento actual."""
    return _ejecutar(
        lambda tenant, dept: {
            "publicaciones": C.listar_publicaciones(tenant, dept, estado, cuenta_id, limite)
        }
    )


@mcp.tool(name="contenidos_estado")
@tenant_tool
def contenidos_estado() -> str:
    """Resume estados de piezas, cuentas y el interruptor global."""
    return _ejecutar(lambda tenant, dept: C.estado_contenidos(tenant, dept))


@mcp.tool(name="registro_guardar")
@tenant_tool
def registro_guardar(
    tipo: str,
    datos_json: str = "",
    estado: str = "",
    pieza_id: str = "",
    clave: str = "",
    fecha: str = "",
) -> str:
    """Guarda un registro editorial del departamento: emision (calendario por canal), compromiso
    (marcas), metrica (histórico diario), conclusion (analítica) o radar (tendencias).
    Con clave es idempotente (p. ej. «PYM-2026-0007-yt» o «2026-11-08|PYM-2026-0007|youtube»):
    si existe, fusiona datos y estado. fecha: AAAA-MM-DD del registro."""
    return _ejecutar(
        lambda tenant, dept: C.guardar_registro(
            tenant, dept, tipo, datos_json, estado, pieza_id, clave, fecha, _actor()
        )
    )


@mcp.tool(name="registro_actualizar")
@tenant_tool
def registro_actualizar(
    registro_id: str, estado: str = "", datos_json: str = "", fecha: str = "", tipo: str = ""
) -> str:
    """Cambia estado, fecha o datos (fusión; null borra) de un registro por id, código o clave."""
    return _ejecutar(
        lambda tenant, dept: {
            "registro": C.actualizar_registro(tenant, dept, registro_id, estado, datos_json, fecha, tipo)
        }
    )


@mcp.tool(name="registro_listar")
@tenant_tool
def registro_listar(
    tipo: str,
    estado: str = "",
    pieza_id: str = "",
    fecha_desde: str = "",
    fecha_hasta: str = "",
    limite: int = 100,
) -> str:
    """Lista registros de un tipo del departamento (estado admite varios separados por comas)."""
    return _ejecutar(
        lambda tenant, dept: {
            "registros": C.listar_registros(
                tenant, dept, tipo, estado, pieza_id, fecha_desde, fecha_hasta, limite
            )
        }
    )


# ─────────────────────────── histórico del sistema de publicación ───────────────────────────
# Lo descargan los MCP de plataforma (wp_/ig_/tt_/yt_sincronizar_historico) a esta misma BD.

from shared import historico as H  # noqa: E402


@mcp.tool(name="historico_estado")
@tenant_tool
def historico_estado() -> str:
    """Estado de la sincronización del histórico por plataforma (WordPress, Instagram, TikTok, YouTube): última
    descarga completa e incremental, si hay una en curso, totales y errores."""
    def op(tenant: str, dept: str) -> dict[str, Any]:
        with H.conexion(tenant) as db:
            return {"sync": [H.estado_sync(db, dept, p) for p in H.PLATAFORMAS_HIST]}
    return _ejecutar(op)


@mcp.tool(name="historico_resumen")
@tenant_tool
def historico_resumen() -> str:
    """Foto del sistema de publicación del departamento: por plataforma, publicaciones por estado, primera y última,
    próximas programadas, errores, publicaciones sin pieza del backlog y comentarios sin responder."""
    return _ejecutar(lambda tenant, dept: H.resumen(tenant, dept))


@mcp.tool(name="historico_listar")
@tenant_tool
def historico_listar(plataforma: str = "", estado: str = "", desde: str = "", hasta: str = "", pieza: str = "",
                     texto: str = "", sin_pieza: bool = False, orden: str = "fecha", limite: int = 50,
                     desplazamiento: int = 0) -> str:
    """Publicaciones del histórico. plataforma: wordpress, instagram, tiktok o youtube (vacío = todas). estado:
    publish/future/draft (blog), publicada, programada, retenida_modo_privado, error, private, unlisted… desde/hasta:
    AAAA-MM-DD. pieza: código <PREFIJO>-AAAA-nnnn. texto: busca en título, texto y URL. sin_pieza: solo las que no
    están casadas con el backlog. orden: fecha, vistas o interacciones. Pagina con limite/desplazamiento."""
    return _ejecutar(lambda tenant, dept: H.listar(
        tenant, dept, plataforma=plataforma, estado=estado, desde=desde, hasta=hasta, pieza=pieza, texto=texto,
        sin_pieza=bool(sin_pieza), orden=orden, limite=limite, desplazamiento=desplazamiento))


@mcp.tool(name="historico_ver")
@tenant_tool
def historico_ver(plataforma: str, id_externo: str, dias_metricas: int = 90) -> str:
    """Una publicación del histórico con todo su detalle, la evolución diaria de sus métricas y sus comentarios."""
    return _ejecutar(lambda tenant, dept: H.ver(tenant, dept, plataforma, id_externo, dias_metricas))


@mcp.tool(name="historico_comentarios")
@tenant_tool
def historico_comentarios(plataforma: str = "", sin_responder: bool = True, desde: str = "", limite: int = 50) -> str:
    """Comentarios del histórico (los de primer nivel), por defecto los que la cuenta aún no ha respondido."""
    return _ejecutar(lambda tenant, dept: H.comentarios(tenant, dept, plataforma=plataforma,
                                                        sin_responder=bool(sin_responder), desde=desde, limite=limite))


@mcp.tool(name="historico_vincular")
@tenant_tool
def historico_vincular(plataforma: str, id_externo: str, pieza: str) -> str:
    """Casa a mano una publicación del histórico con su pieza del backlog (pieza vacía = quitar el vínculo).
    Un vínculo manual no lo cambia la sincronización."""
    return _ejecutar(lambda tenant, dept: H.vincular_manual(tenant, dept, plataforma, id_externo, pieza))


if __name__ == "__main__":
    mcp.run(transport="sse")
