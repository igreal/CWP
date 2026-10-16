#!/usr/bin/env python3
"""MCP Gmail · bandeja del despacho (leer, clasificar, borradores y envío gobernado).

Gobierno recomendado en CWP:
  read      gmail_buscar, gmail_leer, gmail_hilo, gmail_etiquetas, gmail_adjunto
  external  gmail_crear_borrador, gmail_etiquetar, gmail_enviar
El envío directo (gmail_enviar) no se concede a ningún agente por defecto: los agentes
dejan borradores y una persona los revisa y envía desde Gmail.
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import re
import sys
from email.message import EmailMessage
from email.utils import getaddresses
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP

from shared.tenant_ctx import tenant_tool

from shared import google_client as G

mcp = FastMCP("Gmail", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_GMAIL_PORT", "8110")))

MAX_CUERPO = int(os.getenv("GMAIL_MAX_CUERPO", "12000"))
PREFIJO_ETIQUETAS = os.getenv("GMAIL_PREFIJO_ETIQUETAS", "CWP")


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _gmail():
    return G.service("gmail", "v1")


def _headers(payload: dict[str, Any]) -> dict[str, str]:
    return {h["name"].lower(): h["value"] for h in payload.get("headers", [])}


def _b64url_decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</tr>", "\n", raw)
    raw = re.sub(r"<[^>]+>", "", raw)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(raw)).strip()


def extract_body(payload: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """Texto del mensaje (prefiere text/plain) y lista de adjuntos."""
    plains: list[str] = []
    htmls: list[str] = []
    adjuntos: list[dict[str, Any]] = []

    def walk(part: dict[str, Any]) -> None:
        mime = part.get("mimeType", "")
        body = part.get("body", {}) or {}
        filename = part.get("filename") or ""
        if filename and body.get("attachmentId"):
            adjuntos.append({"adjunto_id": body["attachmentId"], "nombre": filename, "tipo": mime,
                             "bytes": body.get("size", 0)})
        elif mime == "text/plain" and body.get("data"):
            plains.append(_b64url_decode(body["data"]).decode("utf-8", "replace"))
        elif mime == "text/html" and body.get("data"):
            htmls.append(_html_to_text(_b64url_decode(body["data"]).decode("utf-8", "replace")))
        for sub in part.get("parts", []) or []:
            walk(sub)

    walk(payload)
    texto = "\n\n".join(plains) if plains else "\n\n".join(htmls)
    return texto.strip(), adjuntos


def _resumen(msg: dict[str, Any], etiquetas: dict[str, str] | None = None) -> dict[str, Any]:
    h = _headers(msg.get("payload", {}))
    ids = msg.get("labelIds", []) or []
    return {
        "mensaje_id": msg["id"],
        "hilo_id": msg.get("threadId"),
        "fecha": h.get("date"),
        "de": h.get("from"),
        "para": h.get("to"),
        "asunto": h.get("subject"),
        "extracto": html.unescape(msg.get("snippet", "")),
        "no_leido": "UNREAD" in ids,
        "etiquetas": [etiquetas.get(i, i) for i in ids] if etiquetas else ids,
    }


def _label_map() -> dict[str, str]:
    res = _gmail().users().labels().list(userId="me").execute()
    return {lab["id"]: lab["name"] for lab in res.get("labels", [])}


def _label_id(nombre: str, crear: bool) -> str | None:
    nombre = nombre.strip()
    if not nombre:
        return None
    if PREFIJO_ETIQUETAS and not nombre.upper().startswith(("INBOX", "UNREAD", "STARRED", "IMPORTANT", "SPAM", "TRASH")) \
            and not nombre.startswith(f"{PREFIJO_ETIQUETAS}/"):
        nombre = f"{PREFIJO_ETIQUETAS}/{nombre}"
    for lid, lname in _label_map().items():
        if lname.lower() == nombre.lower() or lid == nombre.upper():
            return lid
    if not crear:
        return None
    lab = _gmail().users().labels().create(
        userId="me", body={"name": nombre, "labelListVisibility": "labelShow", "messageListVisibility": "show"}
    ).execute()
    return lab["id"]


def _split(valor: str) -> list[str]:
    return [x.strip() for x in re.split(r"[;,]", valor or "") if x.strip()]


def build_message(para: str, asunto: str, cuerpo: str, cc: str = "", en_respuesta_a: dict[str, str] | None = None) -> EmailMessage:
    destinatarios = [a for _, a in getaddresses(_split(para)) if "@" in a]
    if not destinatarios:
        raise ValueError("Falta un destinatario válido en «para».")
    msg = EmailMessage()
    msg["To"] = ", ".join(destinatarios)
    copias = [a for _, a in getaddresses(_split(cc)) if "@" in a]
    if copias:
        msg["Cc"] = ", ".join(copias)
    msg["Subject"] = asunto or "(sin asunto)"
    if en_respuesta_a:
        if en_respuesta_a.get("message-id"):
            msg["In-Reply-To"] = en_respuesta_a["message-id"]
            refs = (en_respuesta_a.get("references", "") + " " + en_respuesta_a["message-id"]).strip()
            msg["References"] = refs
    msg.set_content(cuerpo or "")
    return msg


def _reply_context(mensaje_id: str) -> tuple[dict[str, str], str]:
    orig = _gmail().users().messages().get(
        userId="me", id=mensaje_id, format="metadata",
        metadataHeaders=["Message-ID", "References", "Subject", "From"],
    ).execute()
    h = _headers(orig.get("payload", {}))
    return h, orig.get("threadId")


def _raw(msg: EmailMessage) -> str:
    return base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")


# ─────────────────────────── tools de lectura ───────────────────────────


@mcp.tool(name="gmail_buscar")
@tenant_tool
def gmail_buscar(consulta: str = "in:inbox is:unread", max_resultados: int = 20) -> str:
    """Busca mensajes con la sintaxis de Gmail (p. ej. «in:inbox is:unread», «from:presidente@x.es newer_than:7d»,
    «label:CWP/incidencias»). Devuelve id, hilo, remitente, asunto, extracto y etiquetas. No marca como leído."""
    try:
        n = max(1, min(int(max_resultados or 20), 50))
        res = _gmail().users().messages().list(userId="me", q=consulta or "", maxResults=n).execute()
        etiquetas = _label_map()
        mensajes = []
        for ref in res.get("messages", []) or []:
            m = _gmail().users().messages().get(
                userId="me", id=ref["id"], format="metadata", metadataHeaders=["From", "To", "Subject", "Date"]
            ).execute()
            mensajes.append(_resumen(m, etiquetas))
        return _json({"ok": True, "consulta": consulta, "total": len(mensajes), "mensajes": mensajes,
                      "hay_mas": bool(res.get("nextPageToken"))})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="gmail_leer")
@tenant_tool
def gmail_leer(mensaje_id: str) -> str:
    """Lee un mensaje completo: cabeceras, cuerpo en texto y lista de adjuntos (adjunto_id para gmail_adjunto)."""
    try:
        m = _gmail().users().messages().get(userId="me", id=mensaje_id, format="full").execute()
        texto, adjuntos = extract_body(m.get("payload", {}))
        out = _resumen(m, _label_map())
        truncado = len(texto) > MAX_CUERPO
        out.update({"ok": True, "cc": _headers(m.get("payload", {})).get("cc"),
                    "cuerpo": texto[:MAX_CUERPO], "truncado": truncado, "adjuntos": adjuntos})
        return _json(out)
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="gmail_hilo")
@tenant_tool
def gmail_hilo(hilo_id: str) -> str:
    """Lee una conversación completa (todos los mensajes del hilo, en orden), para responder con contexto."""
    try:
        t = _gmail().users().threads().get(userId="me", id=hilo_id, format="full").execute()
        mensajes = []
        presupuesto = MAX_CUERPO
        for m in t.get("messages", []) or []:
            texto, adjuntos = extract_body(m.get("payload", {}))
            r = _resumen(m)
            r["cuerpo"] = texto[: max(500, presupuesto // max(1, len(t.get("messages", []))))]
            r["adjuntos"] = adjuntos
            mensajes.append(r)
        return _json({"ok": True, "hilo_id": hilo_id, "mensajes": mensajes})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="gmail_etiquetas")
@tenant_tool
def gmail_etiquetas() -> str:
    """Lista las etiquetas del buzón (las de CWP empiezan por «CWP/»)."""
    try:
        return _json({"ok": True, "etiquetas": sorted(_label_map().values())})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="gmail_adjunto")
@tenant_tool
def gmail_adjunto(mensaje_id: str, adjunto_id: str, nombre: str = "") -> str:
    """Descarga un adjunto (factura, presupuesto, parte) y lo registra como fichero del ciclo o de la conversación."""
    try:
        att = _gmail().users().messages().attachments().get(userId="me", messageId=mensaje_id, id=adjunto_id).execute()
        data = _b64url_decode(att["data"])
        fname = re.sub(r"[^\w.\- ]+", "_", nombre or "adjunto").strip() or "adjunto"
        ctype = "application/pdf" if fname.lower().endswith(".pdf") else "application/octet-stream"
        return _json({
            "ok": True, "nombre": fname, "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "_cwp_artifact": {"filename": fname, "kind": "aportacion", "custodiar": True, "content_type": ctype,
                              "content_base64": base64.b64encode(data).decode("ascii"),
                              "sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)},
        })
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


# ─────────────────────────── tools con efecto ───────────────────────────


@mcp.tool(name="gmail_crear_borrador")
@tenant_tool
def gmail_crear_borrador(para: str, asunto: str, cuerpo: str, cc: str = "", responder_a_id: str = "") -> str:
    """Deja un BORRADOR en Gmail (no se envía). Si responder_a_id es un mensaje, el borrador queda en ese hilo
    con «Re:». Una persona lo revisa y lo envía. Firma siempre como el despacho, nunca como persona concreta."""
    try:
        ctx, hilo = ({}, None)
        if responder_a_id:
            ctx, hilo = _reply_context(responder_a_id)
            if asunto.strip() == "" and ctx.get("subject"):
                asunto = ctx["subject"]
            if asunto and not asunto.lower().startswith("re:"):
                asunto = f"Re: {asunto}"
        msg = build_message(para, asunto, cuerpo, cc, ctx or None)
        body: dict[str, Any] = {"message": {"raw": _raw(msg)}}
        if hilo:
            body["message"]["threadId"] = hilo
        d = _gmail().users().drafts().create(userId="me", body=body).execute()
        return _json({"ok": True, "borrador_id": d["id"], "hilo_id": d.get("message", {}).get("threadId"),
                      "para": msg["To"], "asunto": msg["Subject"],
                      "aviso": "Borrador creado. No se ha enviado: requiere revisión humana en Gmail."})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="gmail_etiquetar")
@tenant_tool
def gmail_etiquetar(mensaje_id: str, anadir: str = "", quitar: str = "", marcar_leido: bool = False) -> str:
    """Clasifica un mensaje: añade/quita etiquetas (separadas por coma; se crean bajo «CWP/» si no existen)
    y opcionalmente lo marca como leído. No borra ni archiva."""
    try:
        add = [x for x in (_label_id(n, crear=True) for n in _split(anadir)) if x]
        rem = [x for x in (_label_id(n, crear=False) for n in _split(quitar)) if x]
        if marcar_leido:
            rem.append("UNREAD")
        if "TRASH" in add or "SPAM" in add:
            return _json({"ok": False, "error": "No se permite mover a papelera ni a spam desde Kiril."})
        _gmail().users().messages().modify(userId="me", id=mensaje_id,
                                           body={"addLabelIds": add, "removeLabelIds": rem}).execute()
        return _json({"ok": True, "mensaje_id": mensaje_id, "anadidas": _split(anadir), "quitadas": _split(quitar),
                      "marcado_leido": marcar_leido})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="gmail_enviar")
@tenant_tool
def gmail_enviar(para: str, asunto: str, cuerpo: str, cc: str = "", responder_a_id: str = "") -> str:
    """ENVÍA un correo desde el buzón del despacho. Efecto externo irreversible: solo con aprobación humana
    registrada en el ciclo. Para el trabajo diario usa gmail_crear_borrador."""
    try:
        ctx, hilo = ({}, None)
        if responder_a_id:
            ctx, hilo = _reply_context(responder_a_id)
            if asunto and not asunto.lower().startswith("re:"):
                asunto = f"Re: {asunto}"
        msg = build_message(para, asunto, cuerpo, cc, ctx or None)
        body: dict[str, Any] = {"raw": _raw(msg)}
        if hilo:
            body["threadId"] = hilo
        sent = _gmail().users().messages().send(userId="me", body=body).execute()
        return _json({"ok": True, "mensaje_id": sent["id"], "hilo_id": sent.get("threadId"), "para": msg["To"],
                      "asunto": msg["Subject"]})
    except Exception as exc:  # noqa: BLE001
        return _json(G.error_payload(exc))


@mcp.tool(name="gmail_estado")
@tenant_tool
def gmail_estado() -> str:
    """Comprueba la conexión: cuenta autorizada, total de mensajes y alias de recursos configurados."""
    try:
        est = G.estado()
        perfil = _gmail().users().getProfile(userId="me").execute()
        return _json({"ok": True, "cuenta": perfil.get("emailAddress"), "mensajes": perfil.get("messagesTotal"), **est})
    except Exception as exc:  # noqa: BLE001
        return _json({**G.error_payload(exc), **G.estado()})


if __name__ == "__main__":
    mcp.run(transport="sse")
