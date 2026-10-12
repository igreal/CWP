"""Contrato común de las fuentes: cada lector devuelve elementos normalizados (``RawItem``).

La ingesta no sabe de Graph, Jira ni ficheros: solo de artefactos con sus eventos. Así la
fuente de demostración y las reales recorren exactamente el mismo camino.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


class SourceError(RuntimeError):
    """Error de una fuente (credenciales, permisos, red). Se guarda en la fuente y no para la campaña."""


@dataclass
class RawEvent:
    ts: datetime
    action: str                       # envia · responde · reenvia · crea · edita · versiona · comparte · transiciona · comenta · asigna
    actor_email: Optional[str] = None
    actor_name: Optional[str] = None
    recipients: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class RawItem:
    external_id: str
    kind: str                         # email · adjunto · fichero · issue · comentario
    title: Optional[str] = None
    path: Optional[str] = None
    url: Optional[str] = None
    mime: Optional[str] = None
    size: Optional[int] = None
    content_hash: Optional[str] = None
    version_count: int = 1
    editors: list[str] = field(default_factory=list)   # correos de quienes lo han editado
    location_kind: Optional[str] = None  # biblioteca · bandeja · temporal · proyecto · sistema
    thread_key: Optional[str] = None
    parent_external_id: Optional[str] = None
    reply_to_external_id: Optional[str] = None
    mailbox: Optional[str] = None
    folder: Optional[str] = None
    created: Optional[datetime] = None
    modified: Optional[datetime] = None
    urls: list[str] = field(default_factory=list)       # URLs citadas (SharePoint en un correo…)
    meta: dict[str, Any] = field(default_factory=dict)  # estado Jira, cabeceras, etiqueta de sensibilidad…
    text: Optional[str] = None                          # solo con nivel de contenido ≥ muestra
    events: list[RawEvent] = field(default_factory=list)


@dataclass
class FetchResult:
    items: list[RawItem]
    cursor: dict[str, Any]
    more: bool = False


class BaseSource:
    kind = "base"

    def __init__(self, db, source, campaign):
        self.db = db
        self.source = source
        self.campaign = campaign
        self.config: dict[str, Any] = dict(source.config or {})

    @property
    def wants_content(self) -> bool:
        return (self.campaign.content_level or "metadatos") != "metadatos"

    def fetch(self, cursor: dict[str, Any], limit: int) -> FetchResult:  # pragma: no cover - interfaz
        raise NotImplementedError

    def check(self) -> dict[str, Any]:
        """Prueba de conexión sin leer datos (para la consola)."""
        return {"ok": True}
