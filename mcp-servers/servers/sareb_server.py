#!/usr/bin/env python3
"""MCP SAREB / DE-VAYS · ALSPM_OTHERS (dbo + qprnx)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared.db import DatabaseError
from shared.published_examples import EXAMPLE_CODE_FORMAT
from shared.queries import sareb
from shared.sql_ids import IdListError

mcp = FastMCP(
    "Sareb",
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("MCP_SAREB_PORT", "8106")),
)


def _json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


@mcp.tool(name="query_bucket_vays")
def query_bucket_vays(ids_sareb: str) -> str:
    """Bucket VAyS: IDs SAREB del perímetro (columna A; entero de 4 a 8 dígitos) → ID PRINEX, inmueble, reserva, DS_VAYS, promoción. Query fija. Los IDs los aporta el perímetro; no hay valores fijos."""
    try:
        return _json(sareb.query_bucket_vays(ids_sareb))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="muestra_bucket_vays")
def muestra_bucket_vays(
    limite: int = 5,
    bucket: str = "",
    con_prinex: bool | None = None,
    reservado: bool | None = None,
    orden: str = "aleatorio",
) -> str:
    """Ventana de la foto viva del bucket VAyS (tope 25). Aleatoria por defecto.

    Elige IDs en una query ligera y rellena el detalle con query_bucket_vays.
    Los filtros solo eligen IDs; las filas tienen que coincidir si luego se
    piden por query_bucket_vays. Vacío = sin filtrar.
    bucket = DES_BUCKET_BALANCE exacto (parametrizado). con_prinex / reservado: true, false o vacío.
    orden: aleatorio (NEWID, por defecto) o id (reproducible al depurar).
    Para fixtures, no para extraer perímetro.
    """
    try:
        return _json(sareb.muestra_bucket_vays(limite, bucket, con_prinex, reservado, orden))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="resumen_bucket_vays")
def resumen_bucket_vays() -> str:
    """Agregados de la foto viva del bucket VAyS: total, por bucket, PRINEX, DS_VAYS, reservados, contrato. Sin IDs ni JOIN de alquileres. Para elegir filtros de la muestra."""
    try:
        return _json(sareb.resumen_bucket_vays())
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="generar_anexo1_prueba")
def generar_anexo1_prueba(
    n: int = 5,
    bucket: str = "",
    con_prinex: bool | None = None,
    reservado: bool | None = None,
    plazo: str = "",
) -> str:
    """Genera un Anexo1 sintético de PRUEBA (xlsx). NO USAR EN PRODUCCIÓN: un perímetro real mueve activos entre servicers.

    Mismos filtros que muestra_bucket_vays. Formato oficial (cabecera en fila 5, datos desde la 6).
    DES_SERVICER_COMERCIAL y ESTRATEGIA no existen en el bucket: se inventan para
    rellenar el formato (literal 'SMO Anticipa-Aliseda' y rotación A12/A14/B14).
    """
    try:
        return _json(sareb.generar_anexo1_prueba(n, bucket, con_prinex, reservado, plazo))
    except DatabaseError as exc:
        return _json({"error": str(exc), "es_prueba": True, "ids": []})


@mcp.tool(name="datos_basicos_inmueble")
def datos_basicos_inmueble(codigos_inmueble: str) -> str:
    """Ficha básica PRINEX (qprnx) por CODIGO_INMUEBLE_COMPLETO (formato XX-000-000-000-000). Los códigos los aporta el bucket del ciclo; no hay códigos fijos. Alimenta la pestaña PS."""
    try:
        return _json(sareb.datos_basicos_inmueble(codigos_inmueble))
    except (DatabaseError, IdListError) as exc:
        return _json({"ok": False, "error": str(exc)})


# FastMCP y AST leen el docstring literal; la constante es la fuente de verdad.
assert EXAMPLE_CODE_FORMAT in (datos_basicos_inmueble.__doc__ or "")


if __name__ == "__main__":
    mcp.run(transport="sse")
