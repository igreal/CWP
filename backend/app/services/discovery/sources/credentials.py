"""Credenciales de Microsoft 365 y Jira por empresa (cifradas en ``tenant_integrations``).

Se guardan con el mismo mecanismo que las de Google: Fernet con ``CWP_SECRETS_KEY``. La consola
solo ve la cuenta y un resumen enmascarado; nunca el secreto.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.crypto import decrypt_json, encrypt_json, mask_secret
from app.models.tenant import TenantIntegration

M365 = "m365"
JIRA = "jira"
PROVIDERS = (M365, JIRA)

REQUIRED = {
    M365: ("tenant_id", "client_id", "client_secret"),
    JIRA: ("base_url",),
}


def get_credentials(db: Session, provider: str) -> Optional[dict[str, Any]]:
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == provider).first()
    if integ is None or integ.status != "conectado":
        return None
    return decrypt_json(integ.data_enc) or None


def save_credentials(db: Session, provider: str, data: dict[str, Any]) -> TenantIntegration:
    if provider not in PROVIDERS:
        raise ValueError(f"Integración desconocida: {provider}")
    if provider == JIRA:
        from app.utils.outbound_url import validate_outbound_url

        data = dict(data)
        try:
            data["base_url"] = validate_outbound_url(
                data.get("base_url", ""), allow_hosts={"atlassian.net"})
        except ValueError as exc:
            raise ValueError(f"URL de Jira rechazada: {exc}") from exc
    missing = [k for k in REQUIRED[provider] if not str(data.get(k) or "").strip()]
    if provider == JIRA and not (data.get("api_token") or data.get("pat")):
        missing.append("api_token o pat")
    if missing:
        raise ValueError("Faltan datos: " + ", ".join(missing))
    clean = {k: (v.strip() if isinstance(v, str) else v) for k, v in data.items() if v not in (None, "")}
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == provider).first()
    if integ is None:
        integ = TenantIntegration(provider=provider)
        db.add(integ)
    integ.status = "conectado"
    integ.account = (clean.get("email") or clean.get("client_id") or clean.get("base_url") or "")[:255]
    integ.data_enc = encrypt_json(clean)
    integ.meta = {"configurado_en": datetime.utcnow().isoformat(timespec="seconds")}
    db.flush()
    return integ


def delete_credentials(db: Session, provider: str) -> bool:
    integ = db.query(TenantIntegration).filter(TenantIntegration.provider == provider).first()
    if integ is None:
        return False
    db.delete(integ)
    db.flush()
    return True


def summary(db: Session) -> list[dict[str, Any]]:
    out = []
    for provider in PROVIDERS:
        integ = db.query(TenantIntegration).filter(TenantIntegration.provider == provider).first()
        data = decrypt_json(integ.data_enc) if integ is not None else None
        secret = None
        if data:
            secret = mask_secret(data.get("client_secret") or data.get("api_token") or data.get("pat"))
        out.append({
            "proveedor": provider,
            "conectado": bool(integ is not None and integ.status == "conectado"),
            "cuenta": integ.account if integ is not None else None,
            "secreto": secret,
            "actualizado": integ.updated_at.isoformat() if integ is not None and integ.updated_at else None,
        })
    return out
