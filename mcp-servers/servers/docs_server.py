#!/usr/bin/env python3
"""MCP Google Docs · documentos del despacho (convocatorias, actas, certificados, informes).

Las plantillas se nombran por alias (recursos.json: «plantilla:convocatoria», «plantilla:acta»…)
y llevan variables {{VARIABLE}} que docs_desde_plantilla sustituye.

Gobierno recomendado en CWP:
  read      docs_buscar, docs_leer, docs_exportar_pdf
  external  docs_crear, docs_desde_plantilla, docs_anexar
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared.tenant_ctx import tenant_tool

from shared import google_client as G

mcp = FastMCP("Docs", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_DOCS_PORT", "8112")))

MAX_TEXTO = int(os.getenv("DOCS_MAX_TEXTO", "30000"))
DOC_MIME = "application/vnd.google-apps.document"


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _docs():
    return G.service("docs", "v1").documents()


def _drive():
    return G.service("drive", "v3").files()


def doc_to_text(doc: dict[str, Any]) -> str:
    """Texto plano de un documento de Google Docs (párrafos y tablas), con # para títulos."""
    out: list[str] = []

    def para_text(p: dict[str, Any]) -> str:
        return "".join(e.get("textRun", {}).get("content", "") for e in p.get("elements", []))

    def walk(content: list[dict[str, Any]]) -> None:
        for el in content:
            if "paragraph" in el:
                p = el["paragraph"]
                txt = para_text(p)
                style = p.get("paragraphStyle", {}).get("namedStyleType", "")
                m = re.match(r"HEADING_(\d)", style)
                if m and txt.strip():
                    txt = "#" * int(m.group(1)) + " " + txt
                elif style == "TITLE" and txt.strip():
                    txt = "# " + txt
                out.append(txt)
            elif "table" in el:
                for row in el["table"].get("tableRows", []):
                    cells = []
                    for cell in row.get("tableCells", []):
                        parts: list[str] = []
                        for c in cell.get("content", []):
                            if "paragraph" in c:
                                parts.append(para_text(c["paragraph"]).strip())
                        cells.append(" ".join(x for x in parts if x))
                    out.append("| " + " | ".join(cells) + " |\n")
            elif "tableOfContents" in el:
                walk(el["tableOfContents"].get("content", []))

    walk(doc.get("body", {}).get("content", []))
    return re.sub(r"\n{3,}", "\n\n", "".join(out)).strip()


def _u16(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2


def markdown_requests(texto: str, start_index: int = 1) -> list[dict[str, Any]]:
    """Inserta texto con títulos «#», «##», «###» y viñetas «- » como estilos de Docs."""
    lines = (texto or "").replace("\r\n", "\n").split("\n")
    plain: list[str] = []
    styles: list[tuple[int, int, str]] = []
    bullets: list[tuple[int, int]] = []
    idx = start_index
    for line in lines:
        m = re.match(r"^(#{1,3})\s+(.*)$", line)
        b = re.match(r"^\s*[-*]\s+(.*)$", line)
        content = m.group(2) if m else (b.group(1) if b else line)
        seg = content + "\n"
        if m:
            styles.append((idx, idx + _u16(seg), f"HEADING_{len(m.group(1))}"))
        if b:
            bullets.append((idx, idx + _u16(seg)))
        plain.append(seg)
        idx += _u16(seg)  # Docs indexa en unidades UTF-16
    reqs: list[dict[str, Any]] = [{"insertText": {"location": {"index": start_index}, "text": "".join(plain)}}]
    for s, e, st in styles:
        reqs.append({"updateParagraphStyle": {"range": {"startIndex": s, "endIndex": e},
                                              "paragraphStyle": {"namedStyleType": st}, "fields": "namedStyleType"}})
    for s, e in bullets:
        reqs.append({"createParagraphBullets": {"range": {"startIndex": s, "endIndex": e},
                                                "bulletPreset": "BULLET_DISC_CIRCLE_SQUARE"}})
    return reqs


def _parse_vars(raw: Any) -> dict[str, str]:
    if isinstance(raw, dict):
        data = raw
    else:
        try:
            data = json.loads(raw) if raw and str(raw).strip() else {}
        except json.JSONDecodeError as exc:
            raise ValueError(f"variables_json no es JSON válido: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("variables_json debe ser un objeto {VARIABLE: valor}")
    return {str(k).strip("{} ").upper(): "" if v is None else str(v) for k, v in data.items()}


def _carpeta(carpeta: str) -> str | None:
    if not carpeta:
        rec = G.load_recursos()
        return rec.get("carpeta:documentos")
    return G.resolve_id(carpeta, tipo="carpeta")


def _mover(file_id: str, carpeta_id: str | None) -> None:
    if not carpeta_id:
        return
    f = _drive().get(fileId=file_id, fields="parents").execute()
    _drive().update(fileId=file_id, addParents=carpeta_id, removeParents=",".join(f.get("parents", [])),
                    fields="id, parents").execute()


# ─────────────────────────── lectura ───────────────────────────


@mcp.tool(name="docs_buscar")
@tenant_tool
def docs_buscar(nombre: str = "", carpeta: str = "", max_resultados: int = 20) -> str:
    """Busca documentos de Google Docs por nombre (y opcionalmente dentro de una carpeta o alias de carpeta).
    Devuelve también los alias de plantillas disponibles."""
    try:
        q = f"mimeType='{DOC_MIME}' and trashed=false"
        if nombre.strip():
            q += " and name contains '" + nombre.replace("'", "\\'") + "'"
        if carpeta.strip():
            q += f" and '{G.resolve_id(carpeta, tipo='carpeta')}' in parents"
        res = _drive().list(q=q, pageSize=max(1, min(int(max_resultados or 20), 50)),
                            fields="files(id,name,webViewLink,modifiedTime)", orderBy="modifiedTime desc").execute()
        plantillas = {k: v for k, v in G.load_recursos().items() if k.startswith("plantilla:")}
        return _json({"ok": True, "documentos": res.get("files", []), "plantillas": plantillas})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="docs_leer")
@tenant_tool
def docs_leer(documento: str) -> str:
    """Texto de un documento (id, URL o alias), con títulos como «#» y tablas como filas «| a | b |».
    Lista también las variables {{...}} que contenga (útil para plantillas)."""
    try:
        did = G.resolve_id(documento, tipo="plantilla")
        doc = _docs().get(documentId=did).execute()
        texto = doc_to_text(doc)
        variables = sorted(set(re.findall(r"\{\{\s*([A-Z0-9_]+)\s*\}\}", texto)))
        return _json({"ok": True, "documento_id": did, "titulo": doc.get("title"),
                      "url": f"https://docs.google.com/document/d/{did}/edit", "variables": variables,
                      "texto": texto[:MAX_TEXTO], "truncado": len(texto) > MAX_TEXTO})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="docs_exportar_pdf")
@tenant_tool
def docs_exportar_pdf(documento: str, nombre: str = "") -> str:
    """Exporta un documento a PDF y lo registra como fichero del ciclo o de la conversación."""
    try:
        from googleapiclient.http import MediaIoBaseDownload

        did = G.resolve_id(documento, tipo="plantilla")
        meta = _drive().get(fileId=did, fields="name").execute()
        buf = io.BytesIO()
        dl = MediaIoBaseDownload(buf, _drive().export_media(fileId=did, mimeType="application/pdf"))
        done = False
        while not done:
            _, done = dl.next_chunk()
        data = buf.getvalue()
        fname = re.sub(r"[^\w.\- ]+", "_", nombre or meta.get("name") or "documento").strip()
        if not fname.lower().endswith(".pdf"):
            fname += ".pdf"
        digest = hashlib.sha256(data).hexdigest()
        return _json({"ok": True, "nombre": fname, "size_bytes": len(data), "sha256": digest,
                      "_cwp_artifact": {"filename": fname, "kind": "producto", "custodiar": True,
                                        "content_type": "application/pdf", "sha256": digest, "size_bytes": len(data),
                                        "content_base64": base64.b64encode(data).decode("ascii")}})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


# ─────────────────────────── escritura (efecto externo) ───────────────────────────


@mcp.tool(name="docs_crear")
@tenant_tool
def docs_crear(titulo: str, contenido: str, carpeta: str = "") -> str:
    """Crea un documento nuevo con el contenido dado («#», «##», «###» = títulos; «- » = viñetas).
    Sin carpeta, va a la carpeta de documentos del despacho (alias carpeta:documentos) si existe."""
    try:
        doc = _docs().create(body={"title": titulo}).execute()
        did = doc["documentId"]
        if contenido.strip():
            _docs().batchUpdate(documentId=did, body={"requests": markdown_requests(contenido)}).execute()
        _mover(did, _carpeta(carpeta))
        return _json({"ok": True, "documento_id": did, "titulo": titulo,
                      "url": f"https://docs.google.com/document/d/{did}/edit"})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="docs_desde_plantilla")
@tenant_tool
def docs_desde_plantilla(plantilla: str, titulo: str, variables_json: str, carpeta: str = "") -> str:
    """Copia una plantilla (alias como «convocatoria», «acta», «certificado_deuda» o id) con el título dado y
    sustituye cada {{VARIABLE}} por su valor. Devuelve las variables que quedaron sin rellenar: si hay alguna,
    el documento NO está listo y hay que completarlas antes de pedir aprobación."""
    try:
        pid = G.resolve_id(plantilla, tipo="plantilla")
        variables = _parse_vars(variables_json)
        copia = _drive().copy(fileId=pid, body={"name": titulo}).execute()
        did = copia["id"]
        reqs = [{"replaceAllText": {"containsText": {"text": "{{" + k + "}}", "matchCase": True}, "replaceText": v}}
                for k, v in variables.items()]
        reemplazos = 0
        if reqs:
            res = _docs().batchUpdate(documentId=did, body={"requests": reqs}).execute()
            reemplazos = sum(r.get("replaceAllText", {}).get("occurrencesChanged", 0) for r in res.get("replies", []))
        _mover(did, _carpeta(carpeta))
        texto = doc_to_text(_docs().get(documentId=did).execute())
        pendientes = sorted(set(re.findall(r"\{\{\s*([A-Z0-9_]+)\s*\}\}", texto)))
        return _json({"ok": True, "documento_id": did, "titulo": titulo, "reemplazos": reemplazos,
                      "variables_sin_rellenar": pendientes, "listo": not pendientes,
                      "url": f"https://docs.google.com/document/d/{did}/edit"})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="docs_anexar")
@tenant_tool
def docs_anexar(documento: str, contenido: str) -> str:
    """Añade contenido al final de un documento existente (mismo formato que docs_crear). No borra nada."""
    try:
        did = G.resolve_id(documento)
        doc = _docs().get(documentId=did, fields="body/content/endIndex").execute()
        end = max(1, doc["body"]["content"][-1]["endIndex"] - 1)
        _docs().batchUpdate(documentId=did, body={"requests": markdown_requests("\n" + contenido, start_index=end)}).execute()
        return _json({"ok": True, "documento_id": did, "url": f"https://docs.google.com/document/d/{did}/edit"})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="google_preparar_espacio")
@tenant_tool
def google_preparar_espacio(nombre_organizacion: str, demo: bool = False) -> str:
    """Crea (si no existen) la carpeta raíz del despacho en Google Drive, sus subcarpetas, el registro maestro
    (Sheets) y las plantillas (Docs), y guarda los alias («registro», «plantilla:acta»…) para los agentes.
    Idempotente. demo=true rellena el registro con datos de demostración."""
    try:
        from servers.google_preparar import preparar

        rec = preparar(nombre_organizacion.strip() or "Mi despacho", bool(demo))
        return json.dumps({"ok": True, "alias": rec}, ensure_ascii=False)
    except Exception as exc:  # noqa: BLE001
        return json.dumps(G.error_payload(exc), ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="sse")
