"""Autenticación contra Azure SQL con identidad administrada.

Por qué existe este módulo
--------------------------
La cadena ODBC `Authentication=ActiveDirectoryMsi` hace que el driver pida el
token él mismo a IMDS (``169.254.169.254``). Ese endpoint existe en máquinas
virtuales y en el agente de pipeline, pero **no en Azure Container Apps**, donde
la identidad administrada se expone en ``IDENTITY_ENDPOINT`` con la cabecera
``IDENTITY_HEADER``. El driver se queda esperando a una IP que nadie atiende y
la conexión muere con::

    ('HYT00', '[Microsoft][ODBC Driver 18 for SQL Server]Login timeout expired')

Un mensaje engañoso: parece un problema de red o de firewall, y no lo es. Medido
dentro del contenedor el 21/08/2026: DNS y TCP al private endpoint correctos,
IMDS rechazando la conexión, y la misma consulta funcionando al primer intento
en cuanto el token se entrega por ``SQL_COPT_SS_ACCESS_TOKEN``.

Qué hace
--------
Pide el token con ``azure-identity`` —que sí conoce el endpoint de Container
Apps— y se lo pasa al driver como atributo de conexión. Para que el driver lo
acepte hay que quitar de la cadena ``Authentication`` y ``User Id``: no admite
que se le den las dos formas de autenticación a la vez.

El proveedor de credenciales cachea el token y lo renueva solo, así que el
listener puede llamarse en cada conexión del pool sin coste apreciable.
"""
from __future__ import annotations

import os
import struct
import urllib.parse
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url

from app.core.logger import get_logger

logger = get_logger(__name__)

# Identificador del atributo de conexión de ODBC que transporta el token.
SQL_COPT_SS_ACCESS_TOKEN = 1256

_SQL_SCOPE = "https://database.windows.net/.default"

# Parámetros de la cadena ODBC incompatibles con entregar el token a mano.
_INCOMPATIBLES = ("authentication", "user id", "uid", "pwd", "password")

_credential: Any = None


def _odbc_params(url: str) -> str:
    """Devuelve la cadena ODBC embebida en un DSN de tipo ``odbc_connect``."""
    try:
        return make_url(url).query.get("odbc_connect", "") or ""
    except Exception:  # noqa: BLE001 — una URL ilegible se trata como "no aplica"
        return ""


def uses_managed_identity(url: str) -> bool:
    """¿La URL pide autenticarse con identidad administrada?"""
    return "activedirectorymsi" in _odbc_params(url).lower()


def strip_managed_identity_params(url: str) -> str:
    """Quita de la cadena ODBC lo que impide entregar el token manualmente.

    Conserva el resto de parámetros tal cual (servidor, base, cifrado...).
    """
    parsed = make_url(url)
    odbc = parsed.query.get("odbc_connect")
    if not odbc:
        return url

    conservados = [
        parte
        for parte in odbc.split(";")
        if parte.strip() and parte.split("=", 1)[0].strip().lower() not in _INCOMPATIBLES
    ]
    nuevo = ";".join(conservados)

    # quote_plus para mantener el mismo formato con el que se generó la URL.
    base = url.split("?", 1)[0]
    return f"{base}?odbc_connect={urllib.parse.quote_plus(nuevo)}"


def _client_id() -> str | None:
    """Client ID de la identidad asignada por el usuario, si la hay.

    Sin él, una identidad *user-assigned* no puede resolverse: el proveedor
    intentaría la asignada por el sistema, que en esta aplicación no existe.
    """
    for nombre in (
        "AZURE_SQL_UAMI_CLIENT_ID",
        "AZURE_CLIENT_ID",
        "AZURE_OPENAI_UAMI_CLIENT_ID",
    ):
        valor = os.environ.get(nombre, "").strip()
        if valor:
            return valor
    return None


def _get_credential() -> Any:
    global _credential
    if _credential is not None:
        return _credential

    from azure.identity import DefaultAzureCredential, ManagedIdentityCredential

    client_id = _client_id()
    if client_id:
        _credential = ManagedIdentityCredential(client_id=client_id)
        logger.info(
            "Credencial de SQL: identidad administrada asignada por el usuario",
            extra_data={"client_id": client_id},
        )
    else:
        # Sirve para desarrollo local (az login) y para identidad de sistema.
        _credential = DefaultAzureCredential()
        logger.info("Credencial de SQL: DefaultAzureCredential")
    return _credential


def _token_struct() -> bytes:
    """Empaqueta el token como espera ODBC: longitud + UTF-16-LE."""
    token = _get_credential().get_token(_SQL_SCOPE).token
    crudo = token.encode("utf-16-le")
    return struct.pack(f"<I{len(crudo)}s", len(crudo), crudo)


def register_token_provider(engine: Engine) -> None:
    """Hace que cada conexión del engine lleve el token de la identidad."""

    @event.listens_for(engine, "do_connect")
    def _proveer_token(dialect, conn_rec, cargs, cparams):  # noqa: ANN001, ARG001
        cparams["attrs_before"] = {SQL_COPT_SS_ACCESS_TOKEN: _token_struct()}
        return None  # que SQLAlchemy siga con la conexión normal


def prepare_url(url: str) -> str:
    """URL lista para ``create_engine``.

    Si no se usa identidad administrada la devuelve intacta, de forma que el
    desarrollo local con usuario y contraseña sigue funcionando igual.
    """
    if not uses_managed_identity(url):
        return url
    return strip_managed_identity_params(url)
