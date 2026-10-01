#!/usr/bin/env python3
"""MCP ContaPlus · contabilidad de las comunidades (una empresa de ContaPlus por comunidad).

Lee SUBCTA.DBF y DIARIO.DBF de cada empresa (carpeta compartida, solo lectura) y prepara
lotes de asientos en el fichero de enlace SUENLACE.DAT para que una persona los importe.

Gobierno recomendado en CWP:
  read      contaplus_empresas, contaplus_subcuentas, contaplus_saldos, contaplus_mayor,
            contaplus_buscar_apuntes, contaplus_deudores, contaplus_validar_asientos, contaplus_lotes
  external  contaplus_preparar_enlace   (deja un fichero que otro sistema, ContaPlus, recoge)
"""
from __future__ import annotations

import json
import os
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared.tenant_ctx import tenant_tool

from shared import contaplus as C

mcp = FastMCP("ContaPlus", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_CONTAPLUS_PORT", "8113")))

MAX_FILAS = int(os.getenv("CONTAPLUS_MAX_FILAS", "400"))


def _json(data: Any) -> str:
    def conv(o: Any) -> Any:
        if isinstance(o, Decimal):
            return float(o)
        if hasattr(o, "isoformat"):
            return o.isoformat()
        return str(o)

    return json.dumps(data, ensure_ascii=False, default=conv)


def _err(exc: Exception) -> str:
    return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="contaplus_empresas")
@tenant_tool
def contaplus_empresas() -> str:
    """Empresas de ContaPlus disponibles (una por comunidad): código, nombre, comunidad (ID del registro) y si
    tienen diario. Úsalo para saber qué código de empresa corresponde a cada comunidad."""
    try:
        emps = C.listar_empresas()
        return _json({"ok": True, "empresas": [
            {"empresa": e.codigo, "nombre": e.nombre, "comunidad": e.comunidad, "tiene_diario": bool(e.diario())}
            for e in emps]})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="contaplus_subcuentas")
@tenant_tool
def contaplus_subcuentas(empresa: str, filtro: str = "") -> str:
    """Plan de subcuentas de una empresa. filtro: prefijo numérico («430», «62») o texto del título."""
    try:
        emp = C.empresa(empresa)
        subs = list(C.subcuentas(emp).values())
        if filtro:
            f = C._fold(filtro)
            subs = [s for s in subs if s["subcuenta"].startswith(filtro) or f in C._fold(s["titulo"])]
        return _json({"ok": True, "empresa": emp.codigo, "total": len(subs), "subcuentas": subs[:MAX_FILAS],
                      "truncado": len(subs) > MAX_FILAS})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="contaplus_saldos")
@tenant_tool
def contaplus_saldos(empresa: str, prefijo: str = "", hasta: str = "") -> str:
    """Sumas y saldos por subcuenta (saldo = debe − haber) hasta una fecha (AAAA-MM-DD). prefijo acota el grupo:
    «572» bancos, «430» propietarios, «6» gastos, «7» ingresos, «10» fondo de reserva."""
    try:
        emp = C.empresa(empresa)
        filas = C.saldos(emp, prefijo, C.parse_fecha(hasta, "hasta"))
        filas = [f for f in filas if f["debe"] or f["haber"]] or filas
        tot = {"debe": sum(f["debe"] for f in filas), "haber": sum(f["haber"] for f in filas)}
        tot["saldo"] = tot["debe"] - tot["haber"]
        return _json({"ok": True, "empresa": emp.codigo, "hasta": hasta or None, "prefijo": prefijo or None,
                      "saldos": filas[:MAX_FILAS], "totales": tot, "truncado": len(filas) > MAX_FILAS})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="contaplus_mayor")
@tenant_tool
def contaplus_mayor(empresa: str, subcuenta: str, desde: str = "", hasta: str = "") -> str:
    """Libro mayor de una subcuenta entre dos fechas: saldo inicial, movimientos con saldo acumulado y saldo final."""
    try:
        emp = C.empresa(empresa)
        m = C.mayor(emp, subcuenta.strip(), C.parse_fecha(desde, "desde"), C.parse_fecha(hasta, "hasta"))
        m["truncado"] = len(m["movimientos"]) > MAX_FILAS
        m["movimientos"] = m["movimientos"][-MAX_FILAS:]
        return _json({"ok": True, "empresa": emp.codigo, **m})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="contaplus_buscar_apuntes")
@tenant_tool
def contaplus_buscar_apuntes(empresa: str, texto: str = "", importe: float | None = None, desde: str = "",
                             hasta: str = "") -> str:
    """Busca apuntes por texto (concepto, documento o subcuenta), importe exacto y/o fechas. Útil para conciliar
    movimientos bancarios y localizar pagos."""
    try:
        emp = C.empresa(empresa)
        res = C.buscar_apuntes(emp, texto, Decimal(str(importe)) if importe not in (None, "") else None,
                               C.parse_fecha(desde, "desde"), C.parse_fecha(hasta, "hasta"))
        return _json({"ok": True, "empresa": emp.codigo, "total": len(res), "apuntes": res[:MAX_FILAS],
                      "truncado": len(res) > MAX_FILAS})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="contaplus_deudores")
@tenant_tool
def contaplus_deudores(empresa: str, prefijo: str = "430", minimo: float = 0.01) -> str:
    """Propietarios con saldo deudor (subcuentas 430…): deuda, recibos pendientes y antigüedad en días
    (cobros aplicados a los cargos más antiguos). Base para el control de morosidad y el certificado de deuda."""
    try:
        emp = C.empresa(empresa)
        res = C.deudores(emp, prefijo or "430", Decimal(str(minimo or 0.01)))
        return _json({"ok": True, "empresa": emp.codigo, "comunidad": emp.comunidad, "deudores": res,
                      "total_deuda": sum(r["deuda"] for r in res)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="contaplus_validar_asientos")
@tenant_tool
def contaplus_validar_asientos(empresa: str, asientos_json: str) -> str:
    """Valida asientos SIN escribir nada. Formato: [{"fecha":"2026-09-30","documento":"F-123","concepto":"...",
    "apuntes":[{"subcuenta":"62200000","debe":120.50,"concepto":"Fontanería portal"},
               {"subcuenta":"40000003","haber":120.50}]}]. Comprueba cuadre, subcuentas existentes y longitudes."""
    try:
        emp = C.empresa(empresa)
        norm, errores, avisos = C.normalizar_asientos(emp, asientos_json)
        return _json({"ok": not errores, "empresa": emp.codigo, "errores": errores, "avisos": avisos,
                      "asientos": len(norm), "total": sum((a["total"] for a in norm), Decimal(0)),
                      "siguiente_asiento": C.siguiente_asiento(emp)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="contaplus_preparar_enlace")
@tenant_tool
def contaplus_preparar_enlace(empresa: str, asientos_json: str, lote: str = "", origen: str = "") -> str:
    """Genera un lote de asientos en el fichero de enlace SUENLACE.DAT (carpeta enlace/<empresa>/pendientes/)
    para que una persona lo revise e importe en ContaPlus. No modifica la contabilidad. Valida antes de escribir:
    si hay errores no genera nada. origen: referencia del ciclo o documento que justifica los asientos."""
    try:
        emp = C.empresa(empresa)
        return _json(C.preparar_lote(emp, asientos_json, lote, origen))
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="contaplus_lotes")
@tenant_tool
def contaplus_lotes(empresa: str = "") -> str:
    """Lotes de enlace generados por CWP: pendientes de importar e importados, por empresa."""
    try:
        emp = C.empresa(empresa) if empresa else None
        return _json({"ok": True, "lotes": C.listar_lotes(emp)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


if __name__ == "__main__":
    mcp.run(transport="sse")
