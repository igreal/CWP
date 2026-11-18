"""Cola mínima de notificaciones (JWT: recuperar contraseña y bienvenida)."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.logger import get_logger

logger = get_logger(__name__)


def encolar_notificacion(
    db: Session,
    tipo: str,
    user_id: str,
    payload: dict[str, Any] | None = None,
) -> None:
    """Registra la notificación. El envío SMTP/Graph se configura cuando haya canal."""
    _ = db
    logger.info(
        "Notificación encolada",
        extra_data={"tipo": tipo, "user_id": user_id, "payload_keys": list((payload or {}).keys())},
    )
