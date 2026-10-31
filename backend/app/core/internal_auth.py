"""Autoridad única de los endpoints /api/internal/*.

Fail-closed: sin CWP_INTERNAL_TOKEN (o con el valor de desarrollo
`cwp-internal`, que jamás debe salir a producción) toda llamada interna se
rechaza. Los compose dejan de tener valor por defecto — los scripts lo generan
aleatorio como JWT_SECRET.
"""
from __future__ import annotations

import hmac
import os
from typing import Optional

from fastapi import Header, HTTPException

INTERNAL_TOKEN = os.getenv("CWP_INTERNAL_TOKEN", "")
_DEV_VALUE = "cwp-internal"


def check_internal(token: Optional[str] = Header(None, alias="X-CWP-Internal")) -> None:
    """Dependencia FastAPI: 403 si el token no coincide o no está configurado."""
    valid = (
        bool(INTERNAL_TOKEN)
        and INTERNAL_TOKEN != _DEV_VALUE
        and token is not None
        and hmac.compare_digest(token, INTERNAL_TOKEN)
    )
    if not valid:
        raise HTTPException(403, "Llamada interna no autorizada")
