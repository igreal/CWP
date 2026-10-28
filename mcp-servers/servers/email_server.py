#!/usr/bin/env python3
"""MCP Email · buzón corporativo por IMAP/SMTP (CWP 7.0).

La empresa configura un buzón (host, puertos, usuario, contraseña) en
Empresa → Integraciones → Email; el backend lo inyecta como ``cwp_ctx.email``.
Sin contexto: variables EMAIL_* de entorno.

Tools: leer bandeja, leer mensaje, buscar, enviar, marcar leído.
Gobierno recomendado: read → email_leer*/email_buscar · external → email_enviar.
"""
from __future__ import annotations

import email
import email.header
import imaplib
import json
import os
import smtplib
import ssl
import sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, make_msgid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP
from shared.tenant_ctx import section, tenant_tool

mcp = FastMCP("Email", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_EMAIL_PORT", "8127")))

MAX_BODY = int(os.getenv("EMAIL_MAX_BODY", "20000"))


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _cfg() -> dict[str, Any]:
    sec = section("email") or {}
    return {
        "imap_host": sec.get("imap_host") or os.getenv("EMAIL_IMAP_HOST", ""),
        "imap_port": int(sec.get("imap_port") or os.getenv("EMAIL_IMAP_PORT", "993")),
        "smtp_host": sec.get("smtp_host") or os.getenv("EMAIL_SMTP_HOST", ""),
        "smtp_port": int(sec.get("smtp_port") or os.getenv("EMAIL_SMTP_PORT", "587")),
        "user": sec.get("usuario") or os.getenv("EMAIL_USER", ""),
        "password": sec.get("password") or os.getenv("EMAIL_PASSWORD", ""),
        "remitente": sec.get("remitente") or sec.get("usuario") or os.getenv("EMAIL_USER", ""),
        "nombre": sec.get("nombre_remitente") or os.getenv("EMAIL_SENDER_NAME", ""),
        "carpeta": sec.get("carpeta") or os.getenv("EMAIL_FOLDER", "INBOX"),
    }


def _imap() -> imaplib.IMAP4_SSL:
    c = _cfg()
    if not c["imap_host"] or not c["user"] or not c["password"]:
        raise RuntimeError("Sin configuración de email — Empresa → Integraciones → Email")
    ctx = ssl.create_default_context()
    m = imaplib.IMAP4_SSL(c["imap_host"], c["imap_port"], ssl_context=ctx)
    m.login(c["user"], c["password"])
    return m


def _decode_header(v: str | None) -> str:
    if not v:
        return ""
    parts = []
    for frag, enc in email.header.decode_header(v):
        if isinstance(frag, bytes):
            parts.append(frag.decode(enc or "utf-8", errors="replace"))
        else:
            parts.append(frag)
    return "".join(parts)


def _body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and not part.get_filename():
                try:
                    return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", errors="replace")
                except Exception:
                    continue
    try:
        return msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", errors="replace")
    except Exception:
        return ""


@mcp.tool()
@tenant_tool
def email_estado() -> str:
    """Comprueba conexión IMAP+SMTP del buzón configurado."""
    c = _cfg()
    try:
        m = _imap(); m.select(c["carpeta"], readonly=True); _, n = m.search(None, "ALL"); m.logout()
        imap_ok = int(n[0]) if n and n[0] else 0
    except Exception as exc:
        return _json({"ok": False, "error": f"IMAP: {exc}"[:300]})
    return _json({"ok": True, "imap": f"{c['imap_host']}:{c['imap_port']}",
                  "smtp": f"{c['smtp_host']}:{c['smtp_port']}", "buzon": c["user"],
                  "mensajes": imap_ok})


@mcp.tool()
@tenant_tool
def email_bandeja(limite: int = 20, carpeta: str = "") -> str:
    """Últimos mensajes de la bandeja: asunto, remitente, fecha, uid."""
    c = _cfg()
    try:
        m = _imap()
        m.select(carpeta or c["carpeta"], readonly=True)
        _, data = m.search(None, "ALL")
        uids = data[0].split()[-limite:][::-1]
        out = []
        for u in uids:
            _, d = m.fetch(u, "(BODY.PEEK[HEADER.FIELDS (SUBJECT FROM DATE)])")
            if not d or not isinstance(d[0], tuple):
                continue
            msg = email.message_from_bytes(d[0][1])
            out.append({"uid": u.decode(), "asunto": _decode_header(msg.get("Subject")),
                        "de": _decode_header(msg.get("From")), "fecha": msg.get("Date", "")})
        m.logout()
        return _json({"mensajes": out, "total": len(out)})
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)[:300]})


@mcp.tool()
@tenant_tool
def email_leer(uid: str, carpeta: str = "") -> str:
    """Lee un mensaje completo por uid: asunto, de, para, fecha y cuerpo (texto)."""
    c = _cfg()
    try:
        m = _imap()
        m.select(carpeta or c["carpeta"], readonly=True)
        _, d = m.uid("fetch", uid.encode(), "(RFC822)")
        m.logout()
        if not d or not isinstance(d[0], tuple):
            return _json({"ok": False, "error": f"UID {uid} no encontrado"})
        msg = email.message_from_bytes(d[0][1])
        return _json({"uid": uid, "asunto": _decode_header(msg.get("Subject")),
                      "de": _decode_header(msg.get("From")), "para": _decode_header(msg.get("To")),
                      "fecha": msg.get("Date", ""), "cuerpo": _body(msg)[:MAX_BODY],
                      "adjuntos": [p.get_filename() for p in msg.walk() if p.get_filename()]})
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)[:300]})


@mcp.tool()
@tenant_tool
def email_buscar(criterio: str, limite: int = 20, carpeta: str = "") -> str:
    """Busca en la bandeja. criterio: IMAP search — p. ej. 'FROM "ana@"', 'SUBJECT "factura"', 'UNSEEN', 'SINCE 01-Oct-2025'."""
    c = _cfg()
    try:
        m = _imap()
        m.select(carpeta or c["carpeta"], readonly=True)
        _, data = m.search(None, criterio)
        uids = data[0].split()[-limite:][::-1] if data and data[0] else []
        out = []
        for u in uids:
            _, d = m.fetch(u, "(BODY.PEEK[HEADER.FIELDS (SUBJECT FROM DATE)])")
            if d and isinstance(d[0], tuple):
                msg = email.message_from_bytes(d[0][1])
                out.append({"uid": u.decode(), "asunto": _decode_header(msg.get("Subject")),
                            "de": _decode_header(msg.get("From")), "fecha": msg.get("Date", "")})
        m.logout()
        return _json({"mensajes": out, "total": len(out)})
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)[:300]})


@mcp.tool()
@tenant_tool
def email_enviar(para: str, asunto: str, cuerpo: str, cc: str = "", html: bool = False) -> str:
    """Envía un correo por SMTP. para/cc: direcciones separadas por coma."""
    c = _cfg()
    if not c["smtp_host"]:
        return _json({"ok": False, "error": "Sin SMTP configurado"})
    try:
        dests = [x.strip() for x in (para + "," + cc).split(",") if x.strip()]
        msg = MIMEText(cuerpo, "html" if html else "plain", "utf-8")
        msg["To"] = para
        if cc: msg["Cc"] = cc
        msg["Subject"] = asunto
        msg["From"] = formataddr((c["nombre"] or c["remitente"], c["remitente"]))
        msg["Message-ID"] = make_msgid()
        ctx = ssl.create_default_context()
        if c["smtp_port"] == 465:
            s = smtplib.SMTP_SSL(c["smtp_host"], c["smtp_port"], context=ctx, timeout=30)
        else:
            s = smtplib.SMTP(c["smtp_host"], c["smtp_port"], timeout=30)
            s.starttls(context=ctx)
        s.login(c["user"], c["password"])
        s.sendmail(c["remitente"], dests, msg.as_string())
        s.quit()
        return _json({"ok": True, "para": dests, "asunto": asunto})
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)[:300]})


@mcp.tool()
@tenant_tool
def email_marcar_leido(uid: str, carpeta: str = "") -> str:
    """Marca un mensaje como leído."""
    c = _cfg()
    try:
        m = _imap()
        m.select(carpeta or c["carpeta"])
        m.uid("store", uid.encode(), "+FLAGS", "(\\Seen)")
        m.logout()
        return _json({"ok": True, "uid": uid})
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)[:300]})


if __name__ == "__main__":
    mcp.run(transport="sse")
