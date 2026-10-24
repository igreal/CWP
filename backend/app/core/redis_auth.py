"""Autenticación contra Azure Cache for Redis con identidad administrada.

Por qué existe este módulo
--------------------------
``REDIS-CWP-PRO`` tiene ``disableAccessKeyAuthentication: true``: la
autenticación por clave de acceso está deshabilitada a propósito y el servidor
rechaza cualquier clave, sea o no la correcta, con::

    redis.exceptions.AuthenticationError: invalid username-password pair

Un mensaje que despista, porque suena a credencial equivocada. Comprobado el
21/08/2026 desde el contenedor: la clave guardada coincidía byte a byte con la
primaria del recurso y aun así fallaban las cuatro formas de conectar.

La única vía admitida es Microsoft Entra ID, que en Redis funciona así:

* usuario   → *object ID* (principal) de la identidad, no el *client ID*
* contraseña → token de acceso para el ámbito ``https://redis.azure.com``

Además hace falta una *directiva de acceso de datos* asignada a esa identidad
sobre el caché; sin ella la autenticación falla igual aunque el token sea válido.

Renovación del token
--------------------
El token caduca. Usamos un ``CredentialProvider`` de redis-py en lugar de pasar
la contraseña una sola vez, de modo que cada reconexión pida credenciales
frescas. ``azure-identity`` cachea internamente y solo renueva cuando toca.
"""
from __future__ import annotations

import os
from typing import Any

from redis.credentials import CredentialProvider

from app.core.logger import get_logger

logger = get_logger(__name__)

_REDIS_SCOPE = "https://redis.azure.com/.default"


class EntraIdCredentialProvider(CredentialProvider):
    """Entrega (object_id, token) fresco en cada conexión."""

    def __init__(self, client_id: str | None = None, object_id: str | None = None) -> None:
        self._client_id = client_id
        self._object_id = object_id
        self._credential: Any = None

    def _get_credential(self) -> Any:
        if self._credential is None:
            from azure.identity import DefaultAzureCredential, ManagedIdentityCredential

            if self._client_id:
                self._credential = ManagedIdentityCredential(client_id=self._client_id)
            else:
                self._credential = DefaultAzureCredential()
        return self._credential

    def get_credentials(self) -> tuple[str, str]:
        token = self._get_credential().get_token(_REDIS_SCOPE).token
        usuario = self._object_id or _oid_desde_token(token) or ""
        return usuario, token


def _oid_desde_token(token: str) -> str | None:
    """Extrae el ``oid`` del JWT para no depender de configurarlo a mano.

    Solo se lee el cuerpo del token, que ya es nuestro; no se valida firma
    porque no somos el destinatario que lo verifica.
    """
    import base64
    import json

    try:
        cuerpo = token.split(".")[1]
        cuerpo += "=" * (-len(cuerpo) % 4)  # relleno base64url
        datos = json.loads(base64.urlsafe_b64decode(cuerpo))
        return datos.get("oid")
    except Exception:  # noqa: BLE001 — si no se puede leer, se usa lo configurado
        return None


def usa_entra_id() -> bool:
    """¿Hay que autenticarse con Entra ID en lugar de con clave?

    Se activa cuando se fuerza por variable de entorno o cuando la URL apunta a
    Azure Cache for Redis sin clave configurada (allí la clave está deshabilitada
    a propósito). Un Redis local u on-prem sin contraseña no debe intentar
    Entra: no hay identidad Azure y la conexión quedaría muerta.
    """
    forzado = os.environ.get("REDIS_USE_ENTRA_ID", "").strip().lower()
    if forzado in {"1", "true", "yes"}:
        return True
    if forzado in {"0", "false", "no"}:
        return False
    host = os.environ.get("REDIS_URL", "").strip().lower()
    return ".redis.cache.windows.net" in host and not os.environ.get("REDIS_PASSWORD", "").strip()


def build_credential_provider() -> EntraIdCredentialProvider:
    client_id = (
        os.environ.get("AZURE_REDIS_UAMI_CLIENT_ID", "").strip()
        or os.environ.get("AZURE_CLIENT_ID", "").strip()
        or os.environ.get("AZURE_OPENAI_UAMI_CLIENT_ID", "").strip()
        or None
    )
    object_id = os.environ.get("AZURE_REDIS_PRINCIPAL_ID", "").strip() or None
    logger.info(
        "Redis: autenticación con Microsoft Entra ID",
        extra_data={"client_id": client_id, "object_id_configurado": bool(object_id)},
    )
    return EntraIdCredentialProvider(client_id=client_id, object_id=object_id)
