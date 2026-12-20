#!/usr/bin/env python3
"""MCP utils · Excel y filesystem (transversal). JIRA/SFTP/correo: más adelante."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP
from shared.excel_utils import (
    XLSX_MIME,
    apply_derivadas,
    assert_columnas_conservan_derivadas,
    assert_filtro_dejo_filas,
    cap_hojas,
    data_row_count,
    filter_filas,
    parse_derivadas,
    parse_filtro,
    project_filas,
    read_range,
    validate_workbook,
    workbook_metadata,
    write_workbook_with_meta,
)
from shared.tenant_ctx import field, tenant_tool
from shared.fs_sandbox import (
    DEPOSITO,
    fs_root,
    inspect_zip,
    list_dir,
    resolve_safe,
    safe_filename,
    sha256_file,
    write_bytes,
)
from shared.table_clean import clean_table

mcp = FastMCP(
    "Utils",
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("MCP_UTILS_PORT", "8105")),
)


def _json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _b64_to_bytes(content_base64: str) -> bytes:
    if not content_base64:
        raise ValueError("Falta el contenido del fichero (content_base64). En un ciclo, pasa file_id.")
    try:
        return base64.b64decode(content_base64, validate=True)
    except Exception as exc:
        raise ValueError("content_base64 no es base64 válido") from exc


def _artifact(filename: str, content: bytes | None, *, kind: str, key: str = "", custodiar: bool = True) -> dict:
    payload: dict = {
        "filename": safe_filename(filename),
        "kind": kind,
        "custodiar": custodiar,
    }
    if key:
        payload["context_key"] = key
    if content is not None:
        payload["content_base64"] = base64.b64encode(content).decode("ascii")
        lower = filename.lower()
        if lower.endswith(".xlsx"):
            payload["content_type"] = XLSX_MIME
        elif lower.endswith(".csv"):
            payload["content_type"] = "text/csv"
        else:
            payload["content_type"] = "application/octet-stream"
        payload["sha256"] = hashlib.sha256(content).hexdigest()
        payload["size_bytes"] = len(content)
    return payload


@mcp.tool(name="excel_metadatos")
def excel_metadatos(file_id: str = "", content_base64: str = "") -> str:
    """Forma del libro: hojas con ultima_fila, ultima_columna y dimensión. No lee celdas.

    Llama esto ANTES de excel_rango para saber el tamaño de cada hoja.
    """
    try:
        parsed = workbook_metadata(_b64_to_bytes(content_base64))
        parsed["file_id"] = file_id or None
        return _json(parsed)
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="excel_rango")
def excel_rango(
    file_id: str = "",
    content_base64: str = "",
    hoja: str | int = "",
    desde: str = "A1",
    hasta: str = "",
) -> str:
    """Celdas literales de un rango A1. Sin cabecera ni interpretación.

    hoja vacía o 0 = primera; entero = índice 0-based; texto = nombre. hasta vacío = final de hoja, acotado por presupuesto de celdas.
    Si la cabecera no está en A1, el llamante indica desde. No asumas una fila de negocio.
    Celda vacía = null. Fechas en ISO, números como números. rango es lo realmente devuelto.
    Si truncado, aviso indica la celda por la que continuar.
    """
    try:
        parsed = read_range(
            _b64_to_bytes(content_base64),
            hoja=hoja,
            desde=desde or "A1",
            hasta=hasta,
        )
        parsed["file_id"] = file_id or None
        return _json(parsed)
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="excel_validar")
def excel_validar(
    file_id: str = "",
    content_base64: str = "",
    plantilla: str = "",
    hojas_min: int = 0,
    columnas_json: str = "",
    cabecera_fila: int = 0,
    filas_vacias_json: str = "",
    columnas_exactas: bool = False,
) -> str:
    """Valida estructura de un Excel. Las plantillas son presets (nº de hojas, fila de cabecera, filas vacías), no nombres de un ciclo. Las columnas se exigen con columnas_json, leídas en la fila de cabecera."""
    try:
        cols = json.loads(columnas_json) if columnas_json.strip() else None
        if cols is not None and not isinstance(cols, list):
            return _json({"ok": False, "error": "columnas_json debe ser una lista JSON de nombres"})
        vacias = json.loads(filas_vacias_json) if filas_vacias_json.strip() else None
        if vacias is not None and not isinstance(vacias, list):
            return _json({"ok": False, "error": "filas_vacias_json debe ser una lista JSON de enteros"})
        result = validate_workbook(
            _b64_to_bytes(content_base64),
            plantilla=plantilla,
            hojas_min=hojas_min or None,
            columnas_requeridas=cols,
            cabecera_fila=cabecera_fila or None,
            filas_vacias=vacias,
            columnas_exactas=columnas_exactas,
        )
        result["file_id"] = file_id or None
        return _json(result)
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


def _parse_hojas_arg(raw: Any, *, campo: str) -> list | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str):
        parsed = json.loads(raw)
        if not isinstance(parsed, list):
            raise ValueError(f"{campo} debe ser una lista JSON")
        return parsed
    raise ValueError(f"{campo} debe ser una lista JSON")


def _copy_filtro(raw: Any) -> dict | None:
    try:
        parsed = parse_filtro(raw)
    except ValueError:
        return raw if isinstance(raw, dict) else None
    if parsed is None or not isinstance(raw, dict):
        return None
    return raw


def _copy_derivadas(raw: Any) -> list | None:
    try:
        parsed = parse_derivadas(raw)
    except ValueError:
        return raw if isinstance(raw, list) else None
    if parsed is None or not isinstance(raw, list):
        return None
    return parsed


def _nombre_sanitized_aviso(pedido: str, guardado: str) -> str | None:
    """Aviso si safe_filename cambió el nombre, salvo por añadir la extensión."""
    raw = str(pedido or "").strip()
    stored = str(guardado or "").strip()
    if not raw or stored == raw:
        return None
    if not any(raw.lower().endswith(ext) for ext in (".xlsx", ".xls", ".xlsm", ".csv")):
        for ext in (".xlsx", ".xls", ".xlsm", ".csv"):
            if stored == f"{raw}{ext}":
                return None
    return (
        f"El nombre pedido «{raw}» contenía caracteres no admitidos "
        f"y se guardó como «{stored}»."
    )


def _merge_aviso(*parts: str | None) -> str | None:
    texts = [p.strip() for p in parts if isinstance(p, str) and p.strip()]
    if not texts:
        return None
    return " ".join(texts)


def _referencias_meta(
    hojas_ref: list | None,
    resoluciones: list[dict] | None = None,
) -> list[dict]:
    by_hoja = {
        str(item.get("hoja") or "").strip(): str(item.get("plantilla_hoja") or "").strip()
        for item in (resoluciones or [])
        if isinstance(item, dict) and str(item.get("hoja") or "").strip()
        and str(item.get("plantilla_hoja") or "").strip()
    }
    out: list[dict] = []
    for item in hojas_ref or []:
        if not isinstance(item, dict):
            continue
        ref = {
            "hoja": str(item.get("hoja") or item.get("nombre") or "").strip(),
            "desde": str(item.get("desde") or "").strip(),
        }
        how = by_hoja.get(ref["hoja"])
        if how:
            ref["plantilla_hoja"] = how
        cols = item.get("columnas")
        if isinstance(cols, list) and cols:
            ref["columnas"] = [str(c) for c in cols]
        filtro = _copy_filtro(item.get("filtro"))
        if filtro is not None:
            ref["filtro"] = filtro
        derivadas = _copy_derivadas(item.get("derivadas"))
        if derivadas is not None:
            ref["derivadas"] = derivadas
        cruzar = item.get("cruzar")
        if isinstance(cruzar, dict) and cruzar:
            ref["cruzar"] = cruzar
        for key in ("filas_entrada", "filas_salida", "derivadas_n", "cruzar_n", "cruzar_sin_pareja", "cabecera_fila"):
            val = item.get(key)
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                continue
            ref[key] = int(val)
        if isinstance(item.get("encabezado"), list):
            ref["encabezado_filas"] = len(item["encabezado"])
        elif isinstance(item.get("encabezado"), dict):
            ref["encabezado"] = {
                k: item["encabezado"][k]
                for k in ("desde", "filas")
                if k in item["encabezado"]
            }
        fmt = item.get("formato_fecha")
        if isinstance(fmt, str) and fmt.strip():
            ref["formato_fecha"] = fmt.strip()
        out.append(ref)
    return out


def _ya_contado(item: dict) -> bool:
    return (
        isinstance(item.get("filas_entrada"), (int, float))
        and not isinstance(item.get("filas_entrada"), bool)
        and isinstance(item.get("filas_salida"), (int, float))
        and not isinstance(item.get("filas_salida"), bool)
    )


def _ya_derivadas(item: dict) -> bool:
    val = item.get("derivadas_n")
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _aplicar_filtro_hojas(hojas: list, refs: list | None) -> list:
    """Aplica filtro y derivadas de cada referencia. Si CWP ya lo hizo, no repite."""
    if not refs:
        return hojas
    out = [dict(spec) for spec in hojas]
    for i, item in enumerate(refs):
        if i >= len(out) or not isinstance(item, dict):
            continue
        filas = out[i].get("filas") or out[i].get("rows") or []
        if not isinstance(filas, list):
            raise ValueError(f"filas de «{out[i].get('nombre') or item.get('hoja')}» debe ser una lista")
        raw_filtro = item.get("filtro")
        if parse_filtro(raw_filtro) is not None and not _ya_contado(item):
            n_in = data_row_count(filas)
            filtradas = filter_filas(filas, raw_filtro)
            assert_filtro_dejo_filas(filas, filtradas, raw_filtro)
            filas = filtradas
            item["filas_entrada"] = n_in
            item["filas_salida"] = data_row_count(filas)
        parsed_der = parse_derivadas(item.get("derivadas"))
        if parsed_der is not None and not _ya_derivadas(item):
            filas = apply_derivadas(filas, parsed_der)
            item["derivadas"] = parsed_der
            item["derivadas_n"] = len(parsed_der)
            cols = item.get("columnas")
            if isinstance(cols, list) and cols:
                wanted = [str(c).strip() for c in cols if str(c).strip()]
                assert_columnas_conservan_derivadas(wanted, parsed_der)
                filas = project_filas(filas, wanted)
        cabecera = item.get("cabecera_fila")
        if cabecera not in (None, "", 0):
            out[i]["cabecera_fila"] = cabecera
        encabezado = item.get("encabezado")
        if isinstance(encabezado, list) and encabezado:
            out[i]["encabezado"] = encabezado
        fmt = item.get("formato_fecha")
        if fmt not in (None, ""):
            out[i]["formato_fecha"] = fmt
        out[i] = {**out[i], "filas": filas}
    return out


@mcp.tool(name="excel_escribir")
def excel_escribir(
    nombre: str,
    hojas_json: str = "",
    hojas_ref: str = "",
    hojas_payload: str = "",
    key: str = "",
    kind: str = "producto",
    plantilla_file_id: str = "",
    plantilla_base64: str = "",
) -> str:
    """Escribe un .xlsx. Tablas pequeñas: hojas_json. Resultados de tools del ciclo: hojas_ref (paso:N, columnas, filtro, cruzar, derivadas, cabecera_fila, encabezado y formato_fecha opcionales).
    formato_fecha (p. ej. DD/MM/YYYY) es opt-in por hoja: convierte YYYY-MM-DD del encabezado a fecha Excel con ese formato. Sin él, las fechas se quedan en texto.
    plantilla_file_id: .xlsx de formato (colores, anchos, formatos de número, autofiltro). CWP inyecta los bytes. Sin plantilla, libro en blanco.
    """
    try:
        refs = _parse_hojas_arg(hojas_ref, campo="hojas_ref") if hojas_ref else None
        payload = _parse_hojas_arg(hojas_payload, campo="hojas_payload") if hojas_payload else None
        small = _parse_hojas_arg(hojas_json, campo="hojas_json") if hojas_json else None
        if refs is not None and payload is None:
            return _json({
                "ok": False,
                "error": (
                    "hojas_ref no llegó hidratado: CWP debe inyectar las filas del paso. "
                    "No se escribe un Excel vacío."
                ),
                "referencias": _referencias_meta(refs),
            })
        if (plantilla_file_id or "").strip() and not (plantilla_base64 or "").strip():
            return _json({
                "ok": False,
                "error": (
                    "plantilla_file_id no llegó hidratado: CWP debe inyectar la plantilla. "
                    "No se escribe un Excel sin el formato de la plantilla."
                ),
            })
        if payload is None and small is None:
            return _json({
                "ok": False,
                "error": "excel_escribir requiere hojas_ref (pasos del ciclo) o hojas_json (tabla pequeña)",
            })
        hojas = _aplicar_filtro_hojas(list(payload or []), refs)
        if small:
            hojas.extend(small)
        if not hojas:
            return _json({"ok": False, "error": "excel_escribir requiere al menos una hoja"})
        hojas, cap = cap_hojas(hojas)
        plantilla = _b64_to_bytes(plantilla_base64) if (plantilla_base64 or "").strip() else None
        content, write_meta = write_workbook_with_meta(hojas, plantilla=plantilla)
        requested = nombre if nombre.endswith(".xlsx") else f"{nombre}.xlsx"
        fname = safe_filename(requested)
        kind_ok = kind if kind in ("producto", "evidencia") else "producto"
        result = {
            "ok": True,
            "nombre": fname,
            "size_bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            "truncado": cap["truncado"],
            "aviso": _merge_aviso(cap["aviso"], _nombre_sanitized_aviso(requested, fname)),
            "celdas": cap["celdas"],
            "_cwp_artifact": _artifact(fname, content, kind=kind_ok, key=key),
        }
        resoluciones = write_meta.get("resoluciones") if isinstance(write_meta, dict) else None
        if refs is not None:
            result["referencias"] = _referencias_meta(refs, resoluciones=resoluciones)
        plantilla_info = write_meta.get("plantilla") if isinstance(write_meta, dict) else None
        if plantilla_info:
            result["plantilla"] = {
                "hojas": plantilla_info.get("hojas") or [],
                "aplicada": True,
            }
            if plantilla_info.get("resoluciones"):
                result["plantilla"]["resoluciones"] = plantilla_info["resoluciones"]
        return _json(result)
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="tabla_limpiar")
def tabla_limpiar(
    nombre_salida: str,
    file_id: str = "",
    content_base64: str = "",
    nombre: str = "",
    hoja: str | int = "",
    cabecera_fila: int = 1,
    quitar_vacias: str = "",
    conservar_columna: str = "",
    conservar_valores: str = "",
    quitar_si_contiene_json: str = "",
    key: str = "",
    kind: str = "producto",
) -> str:
    """Limpia una tabla CSV o xlsx del ciclo y guarda el resultado con otro nombre, en el mismo formato. Las filas no pasan por el modelo.

    Reglas por nombre de columna de la cabecera, en este orden:
    quitar_vacias = lista de columnas; fuera la fila si alguna está vacía.
    conservar_columna + conservar_valores = fuera la fila si el valor no está en la lista. conservar_valores admite la referencia {desde: paso:N, columna}.
    quitar_si_contiene_json = {columna: [textos]}; fuera la fila si contiene alguno (literal).
    Las filas totalmente en blanco se quitan siempre. cabecera_fila = fila de la cabecera (1 por defecto).
    Devuelve recuentos por regla y los valores de la lista sin ninguna fila. El original no se toca.
    """
    try:
        content = _b64_to_bytes(content_base64)
        requested_name = nombre_salida or ""
        out_name = safe_filename(requested_name)
        name_aviso = _nombre_sanitized_aviso(requested_name, out_name)
        if not out_name or out_name in (".", ".."):
            return _json({"ok": False, "error": "nombre_salida es obligatorio"})
        data, content_type, stats = clean_table(
            content,
            nombre=nombre or out_name,
            hoja=hoja,
            cabecera_fila=cabecera_fila or 1,
            quitar_vacias=quitar_vacias,
            conservar_columna=conservar_columna,
            conservar_valores=conservar_valores,
            quitar_si_contiene=quitar_si_contiene_json,
        )
        expected_ext = ".xlsx" if stats["formato"] == "xlsx" else ".csv"
        if not out_name.lower().endswith(expected_ext):
            return _json({
                "ok": False,
                "error": f"nombre_salida debe terminar en {expected_ext}: la entrada es {stats['formato']}",
            })
        kind_ok = kind if kind in ("producto", "evidencia") else "producto"
        artifact = _artifact(out_name, data, kind=kind_ok, key=key)
        artifact["content_type"] = content_type
        cleaned = {
            "ok": True,
            "nombre": out_name,
            "origen": nombre or None,
            "file_id": file_id or None,
            **stats,
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "_cwp_artifact": artifact,
        }
        if name_aviso:
            cleaned["aviso"] = name_aviso
        return _json(cleaned)
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="fs_listar")
def fs_listar(ruta: str = "") -> str:
    """Lista una carpeta del sandbox (inbox, work, deposito). Rutas relativas; no escapa."""
    try:
        return _json({"ok": True, "ruta": ruta or ".", "items": list_dir(ruta)})
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="fs_depositar")
def fs_depositar(file_id: str = "", content_base64: str = "", nombre: str = "") -> str:
    """Deposita un fichero del ciclo en deposito/. Efecto externo: otro sistema puede recogerlo."""
    try:
        content = _b64_to_bytes(content_base64)
        fname = safe_filename(nombre or "deposito.bin")
        rel = f"{DEPOSITO}/{fname}"
        path = write_bytes(rel, content, allow_deposito=True)
        return _json({
            "ok": True,
            "ruta": rel,
            "sha256": sha256_file(path),
            "size_bytes": path.stat().st_size,
            "file_id": file_id or None,
        })
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="fs_recoger")
def fs_recoger(ruta: str, key: str = "") -> str:
    """Recoge un fichero (o ZIP) del sandbox. No custodia el binario: evidencia = sha256 + listado."""
    try:
        path = resolve_safe(ruta)
        if not path.is_file():
            return _json({"ok": False, "error": f"No es un fichero: {ruta}"})
        digest = sha256_file(path)
        zip_info = inspect_zip(path)
        artifact = {
            "filename": path.name,
            "kind": "evidencia",
            "custodiar": False,
            "sha256": digest,
            "size_bytes": path.stat().st_size,
        }
        if key:
            artifact["context_key"] = key
        return _json({
            "ok": True,
            "ruta": str(path.relative_to(fs_root())).replace("\\", "/"),
            "nombre": path.name,
            "sha256": digest,
            "size_bytes": path.stat().st_size,
            **zip_info,
            "_cwp_artifact": artifact,
        })
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


def _pdf_bytes(file_id: str, content_base64: str, ruta: str, doc_id: str = "") -> bytes:
    if doc_id:
        res = _docs_http("GET", f"/get/{doc_id}{_docs_q()}")
        b64 = res.get("content_base64")
        if not b64:
            raise ValueError(f"No se pudo coger el documento {doc_id}: {res.get('error') or 'sin contenido'}")
        return _b64_to_bytes(str(b64))
    if ruta:
        path = resolve_safe(ruta)
        if not path.is_file():
            raise ValueError(f"No es un fichero del sandbox: {ruta}")
        return path.read_bytes()
    return _b64_to_bytes(content_base64)


def _pdf_reader(file_id: str, content_base64: str, ruta: str, doc_id: str = ""):
    import io

    from pypdf import PdfReader

    return PdfReader(io.BytesIO(_pdf_bytes(file_id, content_base64, ruta, doc_id)))


@mcp.tool(name="pdf_metadatos")
@tenant_tool
def pdf_metadatos(file_id: str = "", content_base64: str = "", ruta: str = "", doc_id: str = "") -> str:
    """Forma del PDF: número de páginas y si tiene texto extraíble. No devuelve contenido.

    Llama esto ANTES de pdf_leer. PDF escaneado (sin capa de texto) → escaneado=true; no hay OCR.
    Origen: file_id del ciclo, ruta del sandbox o doc_id de «Mis documentos» (de docs_listar).
    """
    try:
        reader = _pdf_reader(file_id, content_base64, ruta, doc_id)
        paginas = len(reader.pages)
        muestra = reader.pages[: min(5, paginas)]
        con_texto = sum(1 for p in muestra if (p.extract_text() or "").strip())
        meta = reader.metadata or {}
        return _json({
            "ok": True,
            "paginas": paginas,
            "escaneado": con_texto == 0,
            "titulo": str(meta.title) if meta.title else None,
            "file_id": file_id or None,
        })
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="pdf_leer")
@tenant_tool
def pdf_leer(
    file_id: str = "",
    content_base64: str = "",
    ruta: str = "",
    doc_id: str = "",
    desde: int = 1,
    hasta: int = 0,
    max_chars: int = 14000,
) -> str:
    """Texto extraído de las páginas desde..hasta (1-based; hasta=0 = hasta el final).

    La salida se acota a max_chars. Si queda truncado, siguiente_desde es la página por la que continuar.
    Páginas sin capa de texto (escaneadas) devuelven texto vacío; no hay OCR.
    Origen: file_id del ciclo, ruta del sandbox o doc_id de «Mis documentos» (de docs_listar).
    """
    try:
        reader = _pdf_reader(file_id, content_base64, ruta, doc_id)
        paginas = len(reader.pages)
        ini = max(1, desde)
        fin = paginas if not hasta or hasta <= 0 else min(hasta, paginas)
        if ini > paginas:
            return _json({"ok": False, "error": f"desde={desde} fuera de rango ({paginas} páginas)"})
        chunks: list[str] = []
        usados = 0
        ultima = ini - 1
        for n in range(ini, fin + 1):
            texto = (reader.pages[n - 1].extract_text() or "").strip()
            bloque = f"--- página {n}/{paginas} ---\n{texto}\n"
            if usados + len(bloque) > max_chars:
                resto = max_chars - usados
                if resto > 200:
                    chunks.append(bloque[:resto])
                break
            chunks.append(bloque)
            usados += len(bloque)
            ultima = n
        return _json({
            "ok": True,
            "paginas": paginas,
            "rango": [ini, ultima],
            "texto": "".join(chunks),
            "siguiente_desde": ultima + 1 if ultima < fin else None,
            "file_id": file_id or None,
        })
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="fs_sanear_nombre")
def fs_sanear_nombre(nombre: str) -> str:
    """Normaliza un nombre de fichero (sin rutas ni caracteres peligrosos). No escribe nada."""
    return _json({"ok": True, "original": nombre, "saneado": safe_filename(nombre)})


@mcp.tool(name="fs_renombrar")
def fs_renombrar(origen: str, destino: str) -> str:
    """Renombra dentro de inbox/ o work/. El depósito no se toca por aquí (eso es fs_depositar)."""
    try:
        src = resolve_safe(origen, allow_deposito=False)
        rel_dest = str(destino or "").replace("\\", "/").strip().lstrip("/")
        parts = [p for p in rel_dest.split("/") if p and p not in (".",)]
        root = parts[0] if parts and parts[0] in ("inbox", "work") else None
        rest = "/".join(parts[1:] if root else parts)
        sane_leaf = safe_filename(rest)
        name_aviso = _nombre_sanitized_aviso(rest, sane_leaf) if rest else None
        sane_dest = f"{root}/{sane_leaf}" if root else sane_leaf
        dst = resolve_safe(sane_dest, allow_deposito=False)
        if not src.exists():
            return _json({"ok": False, "error": f"No existe {origen}"})
        dst.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dst)
        rel = str(dst.relative_to(fs_root())).replace("\\", "/")
        result = {"ok": True, "ruta": rel, "nombre": dst.name}
        if name_aviso:
            result["aviso"] = name_aviso
        return _json(result)
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})




# ─────────────────────────── Mis documentos (CWP 7.0) ───────────────────────────
# Los agentes cogen/dejan documentos en el gestor de la empresa llamando a la API
# interna del backend (/api/internal/documentos) — un único dueño de datos.

_DOCS_API = os.getenv("CWP_DOCS_API", "http://backend:8000/api/internal/documentos")
_DOCS_TOKEN = os.getenv("CWP_INTERNAL_TOKEN", "")


def _docs_http(method: str, path: str, payload: dict | None = None) -> dict:
    import urllib.request
    req = urllib.request.Request(
        f"{_DOCS_API}{path}", method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json", "X-CWP-Internal": _DOCS_TOKEN})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _docs_q() -> str:
    t = urllib.parse.quote(field("tenant") or "")
    q = f"?tenant={t}"
    d = field("dept")
    if d:
        q += f"&dept_id={urllib.parse.quote(d)}"
    return q


@mcp.tool(name="docs_listar")
@tenant_tool
def docs_listar(ambito: str = "") -> str:
    """Lista los documentos del gestor «Mis documentos» de la empresa.

    Los agentes ven lo de su departamento y lo general. ambito: "" (todo),
    "general" (compartido entre departamentos) o "departamento" (solo el suyo).
    """
    return _json(_docs_http("GET", f"/list{_docs_q()}"))


@mcp.tool(name="docs_coger")
@tenant_tool
def docs_coger(doc_id: str) -> str:
    """Descarga un documento del gestor por su id → {…, content_base64}.

    Los ids salen de docs_listar. El binario llega en base64 para pasarlo a
    fs_escribir, excel_*, etc.
    """
    return _json(_docs_http("GET", f"/get/{doc_id}{_docs_q()}"))


@mcp.tool(name="docs_dejar")
@tenant_tool
def docs_dejar(filename: str, content_base64: str, ambito: str = "departamento",
               content_type: str = "application/octet-stream") -> str:
    """Deja un documento en «Mis documentos»: visible para el departamento
    (ambito="departamento") o para toda la empresa (ambito="general").
    """
    return _json(_docs_http("POST", "/put", {
        "tenant": field("tenant") or "",
        "filename": filename, "content_base64": content_base64,
        "content_type": content_type, "ambito": ambito,
        "agente": field("agente") or "", "department_id": field("dept")}))




@mcp.tool(name="docs_crear")
@tenant_tool
def docs_crear(filename: str, formato: str, contenido: str, ambito: str = "departamento",
               titulo: str = "") -> str:
    """Crea un documento ofimático y lo deja en «Mis documentos».

    formato: xlsx | docx | pptx | md | csv
    contenido:
      - xlsx: JSON {hojas: {nombre: [[fila], [fila], …]}}
      - docx: JSON {parrafos: [{texto, estilo?}]} — estilos: heading1..3, normal, list
      - pptx: JSON {diapositivas: [{titulo, texto? | puntos?: [...]}]}
      - md:   texto markdown plano
      - csv:  JSON {filas: [[col], [col], …]} o texto CSV
    """
    fmt = (formato or "").lower().lstrip(".")
    import io
    try:
        if fmt == "md":
            blob = contenido.encode("utf-8"); mime = "text/markdown"
        elif fmt == "csv":
            try:
                rows = json.loads(contenido).get("filas")
            except Exception:
                rows = None
            if rows is None:
                blob = contenido.encode("utf-8")
            else:
                import csv as _csv
                buf = io.StringIO(); w = _csv.writer(buf)
                for r in rows: w.writerow(r)
                blob = buf.getvalue().encode("utf-8")
            mime = "text/csv"
        elif fmt == "xlsx":
            from openpyxl import Workbook
            wb = Workbook(); wb.remove(wb.active)
            hojas = json.loads(contenido).get("hojas", {"Hoja1": []})
            for nombre, filas in hojas.items():
                ws = wb.create_sheet(str(nombre)[:31])
                for fila in filas: ws.append(fila)
            bio = io.BytesIO(); wb.save(bio); blob = bio.getvalue()
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        elif fmt == "docx":
            from docx import Document as _Docx
            doc = _Docx()
            if titulo: doc.add_heading(titulo, 0)
            for p in json.loads(contenido).get("parrafos", []):
                est = p.get("estilo", "normal"); txt = p.get("texto", "")
                if est.startswith("heading"): doc.add_heading(txt, int(est[-1]))
                elif est == "list": doc.add_paragraph(txt, style="List Bullet")
                else: doc.add_paragraph(txt)
            bio = io.BytesIO(); doc.save(bio); blob = bio.getvalue()
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        elif fmt == "pptx":
            from pptx import Presentation
            from pptx.util import Inches, Pt
            prs = Presentation()
            for s in json.loads(contenido).get("diapositivas", []):
                slide = prs.slides.add_slide(prs.slide_layouts[1])
                slide.shapes.title.text = s.get("titulo", "")
                body = slide.placeholders[1].text_frame
                puntos = s.get("puntos") or ([s["texto"]] if s.get("texto") else [])
                for i, pto in enumerate(puntos):
                    (body.paragraphs[0] if i == 0 else body.add_paragraph()).text = pto
            bio = io.BytesIO(); prs.save(bio); blob = bio.getvalue()
            mime = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        else:
            return _json({"ok": False, "error": f"Formato no soportado: {fmt} (xlsx|docx|pptx|md|csv)"})
    except Exception as exc:
        return _json({"ok": False, "error": f"No se pudo generar {fmt}: {exc}"})

    return docs_dejar.__wrapped__(filename=filename, content_base64=base64.b64encode(blob).decode(),
                                  ambito=ambito, content_type=mime)




# ─────────────────────────── Workspace DB (CWP 7.0) ───────────────────────────
# Tablas reales que los agentes crean y consultan — sustituye a Excel/Sheets
# para datos estructurados. Misma API interna que docs_*.

_DB_API = os.getenv("CWP_DB_API", "http://backend:8000/api/internal/db")


def _db_http(method: str, path: str, payload: dict | None = None, params: str = "") -> dict:
    import urllib.parse, urllib.request
    q = f"?{params}" if params else ""
    req = urllib.request.Request(
        f"{_DB_API}{path}{q}", method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json", "X-CWP-Internal": _DOCS_TOKEN})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _t() -> str:
    return urllib.parse.quote(field("tenant") or "")


def _d() -> str:
    d = field("dept")
    return f"&dept_id={urllib.parse.quote(d)}" if d else ""


@mcp.tool(name="db_tablas")
@tenant_tool
def db_tablas() -> str:
    """Lista las tablas de la base de datos de la empresa (las del departamento y las generales)."""
    return _json(_db_http("GET", "/tablas", params=f"tenant={_t()}{_d()}"))


@mcp.tool(name="db_crear_tabla")
@tenant_tool
def db_crear_tabla(nombre: str, columnas: str, descripcion: str = "", ambito: str = "departamento") -> str:
    """Crea una tabla real en la base de datos de la empresa.

    columnas: JSON de objetos [{"nombre": "cliente", "tipo": "texto"}, ...]
    tipos: texto, numero, fecha, bool, json. ambito: departamento | general.
    Nombres: minúsculas, dígitos y _, empiezan por letra.
    """
    cols = json.loads(columnas or "[]")
    return _json(_db_http("POST", "/tablas", {
        "tenant": field("tenant"), "nombre": nombre, "columnas": cols,
        "descripcion": descripcion, "ambito": ambito,
        "department_id": field("dept"), "agente": field("agente") or ""}))


@mcp.tool(name="db_leer")
@tenant_tool
def db_leer(tabla: str, filtro: str = "", limite: int = 200) -> str:
    """Lee filas de una tabla. filtro: JSON opcional {"columna": "valor"} (igualdad)."""
    params = f"tenant={_t()}{_d()}"
    if filtro:
        params += f"&filtro={urllib.parse.quote(filtro)}"
    params += f"&limite={limite}"
    return _json(_db_http("GET", f"/{tabla}/filas", params=params))


@mcp.tool(name="db_insertar")
@tenant_tool
def db_insertar(tabla: str, filas: str) -> str:
    """Inserta filas en una tabla. filas: JSON [{"col": "valor", ...}, ...]"""
    return _json(_db_http("POST", f"/{tabla}/filas", {
        "tenant": field("tenant"), "department_id": field("dept"),
        "filas": json.loads(filas or "[]")}))


@mcp.tool(name="db_actualizar")
@tenant_tool
def db_actualizar(tabla: str, filtro: str, cambios: str) -> str:
    """Actualiza filas que cumplan el filtro (obligatorio). filtro/cambios: JSON {"col": "valor"}."""
    return _json(_db_http("PUT", f"/{tabla}/filas", {
        "tenant": field("tenant"), "department_id": field("dept"),
        "filtro": json.loads(filtro or "{}"), "cambios": json.loads(cambios or "{}")}))


@mcp.tool(name="db_borrar")
@tenant_tool
def db_borrar(tabla: str, filtro: str) -> str:
    """Borra filas que cumplan el filtro (obligatorio, igualdad). filtro: JSON."""
    dept = field("dept")
    dp = f"&dept_id={urllib.parse.quote(dept)}" if dept else ""
    return _json(_db_http("DELETE", f"/{tabla}/filas", params=
        f"tenant={urllib.parse.quote(field('tenant') or '')}{dp}&filtro={urllib.parse.quote(filtro or '{}')}"))


@mcp.tool(name="db_eliminar_tabla")
@tenant_tool
def db_eliminar_tabla(tabla: str) -> str:
    """Elimina una tabla entera de la base de datos (irreversible)."""
    return _json(_db_http("DELETE", f"/tablas/{tabla}", params=f"tenant={_t()}{_d()}"))




# ─────────────────────────── Sitio web de la empresa (CWP 8.0) ───────────────────────────

_WEB_API = os.getenv("CWP_WEB_API", "http://backend:8000/api/internal/web")


def _web_http(method: str, path: str, payload: dict | None = None, params: str = "") -> dict:
    q = f"?{params}" if params else ""
    req = urllib.request.Request(
        f"{_WEB_API}{path}{q}", method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json", "X-CWP-Internal": _DOCS_TOKEN})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@mcp.tool(name="web_listar")
def web_listar() -> str:
    """Lista los ficheros del sitio web de la empresa (rutas y tamaños)."""
    return _json(_web_http("GET", "/ficheros"))


@mcp.tool(name="web_leer")
def web_leer(path: str) -> str:
    """Lee un fichero del sitio web (texto; binarios llegan en base64)."""
    import urllib.parse
    return _json(_web_http("GET", "/fichero", params=f"path={urllib.parse.quote(path)}"))


@mcp.tool(name="web_publicar")
def web_publicar(path: str, contenido: str) -> str:
    """Publica/actualiza un fichero del sitio web (html, css, js, md, svg, txt…).
    Máx 512 KB. La página principal es index.html."""
    return _json(_web_http("PUT", "/fichero", {"path": path, "contenido": contenido}))


@mcp.tool(name="web_borrar")
def web_borrar(path: str) -> str:
    """Elimina un fichero del sitio web."""
    import urllib.parse
    return _json(_web_http("DELETE", "/fichero", params=f"path={urllib.parse.quote(path)}"))


if __name__ == "__main__":
    mcp.run(transport="sse")
