"""Envío de correo transaccional de la plataforma (magic link, bienvenida…).

Resolución del servidor SMTP, por este orden:
1. SMTP de la empresa actual (tenant_integrations provider «email», config de
   Integraciones) — cada empresa envía desde su propio remitente.
2. ``CWP_SMTP_*`` del entorno — remitente único de plataforma.
3. Nada configurado → el correo se deja en el log (desarrollo/PRE).
"""
from __future__ import annotations

import os
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger(__name__)


def _tenant_smtp(db: Session) -> Optional[dict[str, Any]]:
    """Credenciales SMTP de la empresa del contexto (tenant_integrations «email»)."""
    try:
        from app.core.crypto import decrypt_json
        from app.models.tenant import TenantIntegration

        integ = (
            db.query(TenantIntegration)
            .filter(TenantIntegration.provider == "email")
            .first()
        )
        if not integ or not integ.data_enc:
            return None
        raw = decrypt_json(integ.data_enc) or {}
    except Exception:  # noqa: BLE001 — integración mal cifrada: caer al SMTP de sistema
        return None
    if not raw.get("smtp_host") or not raw.get("usuario"):
        return None
    return {
        "host": raw["smtp_host"],
        "port": int(raw.get("smtp_port") or 587),
        "user": raw["usuario"],
        "password": raw.get("password") or "",
        "from": raw.get("remitente") or raw["usuario"],
        "from_name": raw.get("nombre_remitente") or "CWP",
    }


def _system_smtp() -> Optional[dict[str, Any]]:
    host = os.getenv("CWP_SMTP_HOST", "").strip()
    if not host:
        return None
    return {
        "host": host,
        "port": int(os.getenv("CWP_SMTP_PORT", "587")),
        "user": os.getenv("CWP_SMTP_USER", ""),
        "password": os.getenv("CWP_SMTP_PASSWORD", ""),
        "from": os.getenv("CWP_SMTP_FROM", "cwp@cognitionworkers.com"),
        "from_name": os.getenv("CWP_SMTP_FROM_NAME", "CWP"),
    }


def smtp_configured(db: Session) -> bool:
    """True si hay un canal de correo utilizable (tenant o sistema)."""
    return _tenant_smtp(db) is not None or _system_smtp() is not None


def send_mail(
    db: Session,
    to: str,
    subject: str,
    text_body: str,
    html_body: Optional[str] = None,
) -> bool:
    """Envía un correo. Devuelve False si no hay SMTP configurado o falla el envío."""
    cfg = _tenant_smtp(db) or _system_smtp()
    if not cfg:
        logger.info(
            "Correo sin enviar (sin SMTP configurado)",
            extra_data={"subject": subject, "to_domain": to.split("@")[-1]},
        )
        return False

    if html_body:
        msg = MIMEMultipart("alternative")
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))
    else:
        msg = MIMEText(text_body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = f"{cfg['from_name']} <{cfg['from']}>" if cfg.get("from_name") else cfg["from"]
    msg["To"] = to

    try:
        ctx = ssl.create_default_context()
        if cfg["port"] == 465:
            s = smtplib.SMTP_SSL(cfg["host"], cfg["port"], context=ctx, timeout=30)
        else:
            s = smtplib.SMTP(cfg["host"], cfg["port"], timeout=30)
            s.starttls(context=ctx)
        if cfg["user"]:
            s.login(cfg["user"], cfg["password"])
        s.sendmail(msg["From"], [to], msg.as_string())
        s.quit()
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("Envío de correo falló", extra_data={"error": str(exc)[:200], "subject": subject})
        return False


def send_magic_link(db: Session, to: str, url: str, tenant_name: str = "") -> bool:
    """Correo de acceso con enlace mágico (texto + HTML sencillo)."""
    empresa = f" · {tenant_name}" if tenant_name else ""
    subject = f"Tu enlace de acceso a CWP{empresa}"
    text_body = (
        f"Hola,\n\n"
        f"Usa este enlace para entrar en CWP{empresa}:\n\n{url}\n\n"
        f"El enlace caduca en 15 minutos y solo puede usarse una vez.\n"
        f"Si no lo has pedido tú, ignora este correo.\n\n"
        f"— CWP · Cognition Workers Platform"
    )
    html_body = f"""<!doctype html>
<html><body style="margin:0;padding:32px 16px;background:#f4f4f2;font-family:Helvetica,Arial,sans-serif;color:#111">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:480px;margin:0 auto;background:#ffffff;border:1px solid #e4e4e0">
    <tr><td style="padding:28px 32px">
      <p style="margin:0 0 4px;font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#888">CWP · Cognition Workers Platform</p>
      <h1 style="margin:0 0 16px;font-size:20px;font-weight:400">Tu enlace de acceso{empresa}</h1>
      <p style="margin:0 0 24px;font-size:14px;line-height:1.5;color:#444">
        Pulsa el botón para entrar. El enlace caduca en <strong>15 minutos</strong> y solo puede usarse una vez.
      </p>
      <p style="margin:0 0 24px">
        <a href="{url}" style="display:inline-block;padding:12px 28px;background:#111;color:#fff;text-decoration:none;font-size:14px;border-radius:999px">
          Entrar en CWP
        </a>
      </p>
      <p style="margin:0 0 8px;font-size:12px;color:#888">Si el botón no funciona, copia esta dirección:</p>
      <p style="margin:0 0 16px;font-size:12px;word-break:break-all"><a href="{url}" style="color:#555">{url}</a></p>
      <p style="margin:0;font-size:12px;color:#888">Si no has pedido este acceso, ignora el correo.</p>
    </td></tr>
  </table>
</body></html>"""
    return send_mail(db, to, subject, text_body, html_body)
