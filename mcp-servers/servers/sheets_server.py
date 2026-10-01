#!/usr/bin/env python3
"""MCP Google Sheets · registros operativos del despacho (comunidades, incidencias, morosidad…).

Las hojas se nombran por id, URL o alias de recursos.json (p. ej. «registro»). Las pestañas
se tratan como tablas: fila 1 = cabecera, cada fila siguiente = un registro.

Gobierno recomendado en CWP:
  read      sheets_buscar, sheets_metadatos, sheets_leer, sheets_consultar
  external  sheets_anexar_fila, sheets_actualizar_fila, sheets_escribir_rango, sheets_crear
"""
from __future__ import annotations

import json
import os
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared.tenant_ctx import tenant_tool

from shared import google_client as G

mcp = FastMCP("Sheets", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_SHEETS_PORT", "8111")))

MAX_FILAS = int(os.getenv("SHEETS_MAX_FILAS", "500"))


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _sheets():
    return G.service("sheets", "v4").spreadsheets()


def _norm(s: Any) -> str:
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode()
    return " ".join(s.lower().split())


def quote_tab(pestana: str) -> str:
    return "'" + str(pestana).replace("'", "''") + "'"


def col_letter(idx: int) -> str:
    """0 → A, 25 → Z, 26 → AA."""
    s = ""
    idx += 1
    while idx:
        idx, r = divmod(idx - 1, 26)
        s = chr(65 + r) + s
    return s


def rows_to_records(values: list[list[Any]]) -> tuple[list[str], list[dict[str, Any]]]:
    if not values:
        return [], []
    header = [str(h).strip() for h in values[0]]
    records = []
    for i, row in enumerate(values[1:], start=2):
        if not any(str(c).strip() for c in row):
            continue
        rec = {"_fila": i}
        for j, h in enumerate(header):
            if h:
                rec[h] = row[j] if j < len(row) else ""
        records.append(rec)
    return header, records


def match_record(rec: dict[str, Any], filtros: dict[str, Any]) -> bool:
    for col, val in filtros.items():
        clave = next((k for k in rec if _norm(k) == _norm(col)), None)
        if clave is None:
            return False
        actual = _norm(rec.get(clave))
        buscado = _norm(val)
        if buscado.startswith("~"):
            if buscado[1:] not in actual:
                return False
        elif actual != buscado:
            return False
    return True


def row_from_dict(header: list[str], datos: dict[str, Any]) -> tuple[list[Any], list[str]]:
    by_norm = {_norm(k): v for k, v in datos.items()}
    fila = [by_norm.pop(_norm(h), "") if h else "" for h in header]
    desconocidas = [k for k in datos if _norm(k) in by_norm]
    return fila, desconocidas


def _parse_json(raw: Any, campo: str, tipo: type) -> Any:
    if isinstance(raw, tipo):
        return raw
    try:
        val = json.loads(raw) if isinstance(raw, str) and raw.strip() else tipo()
    except json.JSONDecodeError as exc:
        raise ValueError(f"{campo} no es JSON válido: {exc}") from exc
    if not isinstance(val, tipo):
        raise ValueError(f"{campo} debe ser {'un objeto' if tipo is dict else 'una lista'} JSON")
    return val


def _get_values(hoja_id: str, rango: str) -> list[list[Any]]:
    res = _sheets().values().get(spreadsheetId=hoja_id, range=rango, valueRenderOption="FORMATTED_VALUE").execute()
    return res.get("values", [])


def _table(hoja: str, pestana: str) -> tuple[str, list[str], list[dict[str, Any]]]:
    sid = G.resolve_id(hoja, tipo="hoja")
    values = _get_values(sid, quote_tab(pestana))
    header, records = rows_to_records(values)
    if not header:
        raise ValueError(f"La pestaña «{pestana}» está vacía o no tiene cabecera en la fila 1.")
    return sid, header, records


# ─────────────────────────── lectura ───────────────────────────


@mcp.tool(name="sheets_buscar")
@tenant_tool
def sheets_buscar(nombre: str = "", max_resultados: int = 20) -> str:
    """Busca hojas de cálculo de Google Drive por nombre. Devuelve id, nombre, URL y última modificación.
    Incluye también los alias configurados (p. ej. «registro»)."""
    try:
        q = "mimeType='application/vnd.google-apps.spreadsheet' and trashed=false"
        if nombre.strip():
            q += " and name contains '" + nombre.replace("'", "\\'") + "'"
        res = G.service("drive", "v3").files().list(
            q=q, pageSize=max(1, min(int(max_resultados or 20), 50)),
            fields="files(id,name,webViewLink,modifiedTime)", orderBy="modifiedTime desc").execute()
        alias = {k: v for k, v in G.load_recursos().items() if k.startswith("hoja") or k == "registro"}
        return _json({"ok": True, "hojas": res.get("files", []), "alias": alias})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="sheets_metadatos")
@tenant_tool
def sheets_metadatos(hoja: str) -> str:
    """Pestañas de la hoja con su tamaño y su cabecera (fila 1). Llamar antes de leer o escribir."""
    try:
        sid = G.resolve_id(hoja, tipo="hoja")
        meta = _sheets().get(spreadsheetId=sid, fields="properties.title,sheets.properties").execute()
        tabs = []
        for s in meta.get("sheets", []):
            p = s["properties"]
            head = _get_values(sid, f"{quote_tab(p['title'])}!1:1")
            tabs.append({"pestana": p["title"], "filas": p.get("gridProperties", {}).get("rowCount"),
                         "columnas": p.get("gridProperties", {}).get("columnCount"),
                         "cabecera": head[0] if head else []})
        return _json({"ok": True, "hoja_id": sid, "titulo": meta["properties"]["title"],
                      "url": f"https://docs.google.com/spreadsheets/d/{sid}", "pestanas": tabs})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="sheets_leer")
@tenant_tool
def sheets_leer(hoja: str, rango: str) -> str:
    """Valores literales de un rango A1 (p. ej. «Comunidades!A1:H50» o «Comunidades»). Sin interpretar cabeceras."""
    try:
        sid = G.resolve_id(hoja, tipo="hoja")
        values = _get_values(sid, rango)
        truncado = len(values) > MAX_FILAS
        return _json({"ok": True, "rango": rango, "filas": values[:MAX_FILAS], "truncado": truncado})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="sheets_consultar")
@tenant_tool
def sheets_consultar(hoja: str, pestana: str, filtros_json: str = "", columnas: str = "", max_filas: int = 200) -> str:
    """Consulta una pestaña como tabla. filtros_json: {"Comunidad": "CP-001", "Estado": "~abiert"} (igualdad sin
    tildes ni mayúsculas; «~» = contiene). columnas: lista separada por comas para limitar la salida.
    Cada registro trae _fila (número de fila) para actualizarlo después."""
    try:
        filtros = _parse_json(filtros_json, "filtros_json", dict)
        _, header, records = _table(hoja, pestana)
        sel = [r for r in records if match_record(r, filtros)] if filtros else records
        cols = [c.strip() for c in columnas.split(",") if c.strip()]
        if cols:
            keep = {_norm(c) for c in cols}
            sel = [{k: v for k, v in r.items() if k == "_fila" or _norm(k) in keep} for r in sel]
        n = max(1, min(int(max_filas or 200), MAX_FILAS))
        return _json({"ok": True, "pestana": pestana, "cabecera": header, "total": len(sel),
                      "registros": sel[:n], "truncado": len(sel) > n})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


# ─────────────────────────── escritura (efecto externo) ───────────────────────────


@mcp.tool(name="sheets_anexar_fila")
@tenant_tool
def sheets_anexar_fila(hoja: str, pestana: str, datos_json: str) -> str:
    """Añade un registro al final de la pestaña. datos_json es un objeto {columna: valor} con los nombres de la
    cabecera; las columnas que falten quedan vacías. «{{ahora}}» se sustituye por la fecha y hora actuales."""
    try:
        datos = _parse_json(datos_json, "datos_json", dict)
        if not datos:
            raise ValueError("datos_json está vacío")
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
        datos = {k: (ahora if str(v).strip() == "{{ahora}}" else v) for k, v in datos.items()}
        sid, header, _ = _table(hoja, pestana)
        fila, desconocidas = row_from_dict(header, datos)
        if desconocidas:
            raise ValueError(f"Columnas que no existen en «{pestana}»: {desconocidas}. Cabecera: {header}")
        res = _sheets().values().append(
            spreadsheetId=sid, range=quote_tab(pestana), valueInputOption="USER_ENTERED",
            insertDataOption="INSERT_ROWS", body={"values": [fila]}).execute()
        return _json({"ok": True, "pestana": pestana, "rango": res.get("updates", {}).get("updatedRange"),
                      "registro": dict(zip(header, fila))})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="sheets_actualizar_fila")
@tenant_tool
def sheets_actualizar_fila(hoja: str, pestana: str, clave_columna: str, clave_valor: str, cambios_json: str) -> str:
    """Actualiza las columnas indicadas del registro cuya clave coincide (p. ej. clave_columna «ID»,
    clave_valor «INC-2026-0042»). Falla si hay 0 o más de 1 coincidencia. No borra filas."""
    try:
        cambios = _parse_json(cambios_json, "cambios_json", dict)
        if not cambios:
            raise ValueError("cambios_json está vacío")
        sid, header, records = _table(hoja, pestana)
        hits = [r for r in records if match_record(r, {clave_columna: clave_valor})]
        if len(hits) != 1:
            raise ValueError(f"{len(hits)} registros con {clave_columna} = {clave_valor}; se necesita exactamente 1.")
        fila_n = hits[0]["_fila"]
        idx = {_norm(h): i for i, h in enumerate(header)}
        data = []
        for k, v in cambios.items():
            if _norm(k) not in idx:
                raise ValueError(f"La columna «{k}» no existe. Cabecera: {header}")
            if str(v).strip() == "{{ahora}}":
                v = datetime.now().strftime("%Y-%m-%d %H:%M")
            data.append({"range": f"{quote_tab(pestana)}!{col_letter(idx[_norm(k)])}{fila_n}", "values": [[v]]})
        _sheets().values().batchUpdate(spreadsheetId=sid, body={"valueInputOption": "USER_ENTERED", "data": data}).execute()
        return _json({"ok": True, "pestana": pestana, "fila": fila_n, "cambios": cambios})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="sheets_escribir_rango")
@tenant_tool
def sheets_escribir_rango(hoja: str, rango: str, valores_json: str) -> str:
    """Escribe una matriz de valores ([[...],[...]]) en un rango A1. Sobrescribe lo que haya: úsalo solo para
    cuadros de cálculo (reparto de derramas, presupuestos), nunca sobre registros existentes."""
    try:
        valores = _parse_json(valores_json, "valores_json", list)
        if not valores or not all(isinstance(r, list) for r in valores):
            raise ValueError("valores_json debe ser una lista de filas (listas)")
        sid = G.resolve_id(hoja, tipo="hoja")
        res = _sheets().values().update(spreadsheetId=sid, range=rango, valueInputOption="USER_ENTERED",
                                        body={"values": valores}).execute()
        return _json({"ok": True, "rango": res.get("updatedRange"), "celdas": res.get("updatedCells")})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="sheets_crear")
@tenant_tool
def sheets_crear(titulo: str, pestanas_json: str = "") -> str:
    """Crea una hoja nueva. pestanas_json: {"Pestaña": ["Col1","Col2"], ...} para crear pestañas con cabecera."""
    try:
        pestanas = _parse_json(pestanas_json, "pestanas_json", dict) if pestanas_json else {}
        body: dict[str, Any] = {"properties": {"title": titulo, "locale": "es_ES", "timeZone": "Europe/Madrid"}}
        if pestanas:
            body["sheets"] = [{"properties": {"title": t, "gridProperties": {"frozenRowCount": 1}}} for t in pestanas]
        ss = _sheets().create(body=body, fields="spreadsheetId,spreadsheetUrl").execute()
        sid = ss["spreadsheetId"]
        data = [{"range": f"{quote_tab(t)}!A1", "values": [cols]} for t, cols in pestanas.items() if cols]
        if data:
            _sheets().values().batchUpdate(spreadsheetId=sid, body={"valueInputOption": "RAW", "data": data}).execute()
        return _json({"ok": True, "hoja_id": sid, "url": ss.get("spreadsheetUrl"), "pestanas": list(pestanas)})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


if __name__ == "__main__":
    mcp.run(transport="sse")
