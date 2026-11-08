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
def pieza_crear(titulo: str, formato: str, serie_id: str = "", datos_json: str = "") -> str:
    """Crea una pieza en estado idea."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.crear_pieza(tenant, dept, titulo, formato, serie_id, datos_json)
        }
    )


@mcp.tool(name="pieza_ver")
@tenant_tool
def pieza_ver(pieza_id: str) -> str:
    """Consulta una pieza, su proveniencia y sus publicaciones."""
    return _ejecutar(lambda tenant, dept: C.ver_pieza(tenant, dept, pieza_id))


@mcp.tool(name="pieza_listar")
@tenant_tool
def pieza_listar(estado: str = "", serie_id: str = "", limite: int = 50) -> str:
    """Lista las piezas del departamento, opcionalmente filtradas por estado o serie."""
    return _ejecutar(
        lambda tenant, dept: {
            "piezas": C.listar_piezas(tenant, dept, estado, serie_id, limite)
        }
    )


@mcp.tool(name="pieza_cambiar_estado")
@tenant_tool
def pieza_cambiar_estado(pieza_id: str, estado: str, motivo: str = "") -> str:
    """Avanza una pieza un estado permitido o la descarta."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.cambiar_estado(tenant, dept, pieza_id, estado, motivo, _actor())
        }
    )


@mcp.tool(name="pieza_registrar_qa")
@tenant_tool
def pieza_registrar_qa(pieza_id: str, ok: bool, motivo: str) -> str:
    """Registra el resultado de QA de una pieza en estado qa."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.registrar_qa(tenant, dept, pieza_id, ok, motivo, _actor())
        }
    )


@mcp.tool(name="pieza_marcar_etiqueta_ia")
@tenant_tool
def pieza_marcar_etiqueta_ia(pieza_id: str) -> str:
    """Marca que la pieza lleva la etiqueta de contenido generado con IA."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.marcar_etiqueta_ia(tenant, dept, pieza_id, _actor())
        }
    )


@mcp.tool(name="pieza_aprobar")
@tenant_tool
def pieza_aprobar(pieza_id: str, aprobador: str) -> str:
    """Aprueba una pieza que superó QA y tiene la etiqueta de IA."""
    return _ejecutar(
        lambda tenant, dept: {
            "pieza": C.aprobar_pieza(tenant, dept, pieza_id, aprobador, _actor())
        }
    )


@mcp.tool(name="pieza_registrar_proveniencia")
@tenant_tool
def pieza_registrar_proveniencia(pieza_id: str, tipo: str, detalle_json: str) -> str:
    """Añade una entrada de proveniencia, por ejemplo prompt, recurso o modelo."""
    return _ejecutar(
        lambda tenant, dept: {
            "proveniencia": C.registrar_proveniencia(
                tenant, dept, pieza_id, tipo, detalle_json, _actor()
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
        lambda tenant, dept: C.listar_destinos(tenant, dept, pieza_id, plataforma)
    )


@mcp.tool(name="publicacion_preparar")
@tenant_tool
def publicacion_preparar(
    pieza_id: str, cuenta_id: str, variante_json: str, publicar_en_iso: str
) -> str:
    """Prepara una publicación sin llamar a la API de la plataforma."""
    return _ejecutar(
        lambda tenant, dept: C.preparar_publicacion(
            tenant, dept, pieza_id, cuenta_id, variante_json, publicar_en_iso, _actor()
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


if __name__ == "__main__":
    mcp.run(transport="sse")
