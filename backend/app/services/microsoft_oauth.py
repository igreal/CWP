import base64
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, status

from app.core.config import settings
from app.core.logger import ErrorCodes, get_logger

logger = get_logger(__name__)


def _get_scopes() -> str:
    scopes = settings.MICROSOFT_SCOPES.strip()
    if not scopes:
        return "openid profile email offline_access User.Read"
    return " ".join(scope for scope in scopes.split() if scope.strip())


def ensure_microsoft_oauth_enabled() -> None:
    if not settings.microsoft_oauth_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Autenticación con Microsoft no configurada",
        )


def build_microsoft_authorization_url(state: str) -> str:
    ensure_microsoft_oauth_enabled()
    params = {
        "client_id": settings.MICROSOFT_CLIENT_ID,
        "response_type": "code",
        "redirect_uri": settings.microsoft_redirect_uri,
        "response_mode": "query",
        "scope": _get_scopes(),
        "state": state,
        "prompt": "select_account",
    }
    tenant = settings.MICROSOFT_TENANT_ID or "common"
    authorize_url = f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize"
    return f"{authorize_url}?{urlencode(params)}"


async def exchange_code_for_microsoft_user(code: str) -> Dict[str, Any]:
    ensure_microsoft_oauth_enabled()
    token_url = f"https://login.microsoftonline.com/{settings.MICROSOFT_TENANT_ID}/oauth2/v2.0/token"
    data = {
        "client_id": settings.MICROSOFT_CLIENT_ID,
        "client_secret": settings.MICROSOFT_CLIENT_SECRET,
        "scope": _get_scopes(),
        "code": code,
        "redirect_uri": settings.microsoft_redirect_uri,
        "grant_type": "authorization_code",
    }

    async with httpx.AsyncClient(timeout=15) as client:
        try:
            token_response = await client.post(
                token_url,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
        except httpx.HTTPError as exc:
            logger.error(
                "Error de red al intercambiar código OAuth de Microsoft",
                ErrorCodes.SERVICE_UNAVAILABLE,
                exc_info=exc,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No se pudo conectar con Microsoft",
            )

    if token_response.status_code >= 400:
        logger.log_security_event(
            "microsoft_oauth_token_failed",
            {"status": token_response.status_code},
            "warning",
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se pudo completar la autenticación con Microsoft",
        )

    tokens = token_response.json()
    access_token = tokens.get("access_token")
    if not access_token:
        logger.error(
            "Token de acceso de Microsoft no presente en la respuesta",
            ErrorCodes.SERVICE_UNAVAILABLE,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Microsoft no devolvió un token válido",
        )

    user_data = await _fetch_graph_user(access_token)
    _validate_allowed_domain(user_data)

    result = {
        "email": _extract_email(user_data),
        "first_name": user_data.get("givenName"),
        "last_name": user_data.get("surname"),
        "display_name": user_data.get("displayName"),
        "microsoft_id": user_data.get("id"),
    }
    avatar_url = await _fetch_graph_photo(access_token)
    if avatar_url:
        result["avatar_url"] = avatar_url
    return result


async def _fetch_graph_user(access_token: str) -> Dict[str, Any]:
    graph_url = "https://graph.microsoft.com/v1.0/me"
    params = {"$select": "id,displayName,givenName,surname,userPrincipalName,mail"}

    async with httpx.AsyncClient(timeout=15) as client:
        try:
            response = await client.get(
                graph_url,
                params=params,
                headers={"Authorization": f"Bearer {access_token}"},
            )
        except httpx.HTTPError as exc:
            logger.error(
                "Error de red al consultar Microsoft Graph",
                ErrorCodes.SERVICE_UNAVAILABLE,
                exc_info=exc,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No se pudo obtener la información del perfil de Microsoft",
            )

    if response.status_code >= 400:
        logger.log_security_event(
            "microsoft_graph_user_failed",
            {"status": response.status_code},
            "warning",
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Microsoft no devolvió los datos del usuario",
        )
    return response.json()


async def _fetch_graph_photo(access_token: str) -> Optional[str]:
    photo_url = "https://graph.microsoft.com/v1.0/me/photos/240x240/$value"
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            response = await client.get(
                photo_url,
                headers={"Authorization": f"Bearer {access_token}"},
            )
        except httpx.HTTPError:
            return None

    if response.status_code == 404 or response.status_code >= 400:
        return None

    photo_bytes = response.content
    if len(photo_bytes) > 500 * 1024:
        return None

    content_type = response.headers.get("content-type", "image/jpeg").split(";")[0].strip()
    if content_type not in ("image/jpeg", "image/jpg", "image/png", "image/gif"):
        content_type = "image/jpeg"
    b64 = base64.b64encode(photo_bytes).decode("ascii")
    return f"data:{content_type};base64,{b64}"


def _extract_email(user_data: Dict[str, Any]) -> str:
    email = user_data.get("mail") or user_data.get("userPrincipalName")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Microsoft no devolvió un email válido",
        )
    return email.lower()


def _allowed_domains() -> list[str]:
    raw = (settings.MICROSOFT_ALLOWED_DOMAIN or "").lower().strip()
    if not raw:
        return []
    return [part.strip().lstrip("@") for part in raw.split(",") if part.strip()]


def _validate_allowed_domain(user_data: Dict[str, Any]) -> None:
    domains = _allowed_domains()
    if not domains:
        return
    email = _extract_email(user_data)
    if not any(email.endswith(f"@{domain}") for domain in domains):
        logger.log_security_event(
            "microsoft_oauth_domain_blocked",
            {"email": email, "allowed_domains": domains},
            "warning",
        )
        allowed = ", ".join(f"@{d}" for d in domains)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Solo se permiten cuentas de {allowed}",
        )
