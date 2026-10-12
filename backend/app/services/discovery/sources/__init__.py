"""Registro de fuentes por tipo."""
from __future__ import annotations

from app.services.discovery.sources.base import BaseSource, FetchResult, RawEvent, RawItem, SourceError


def source_class(kind: str) -> type[BaseSource]:
    if kind == "demo":
        from app.services.discovery.sources.demo import DemoSource

        return DemoSource
    if kind == "m365_mail":
        from app.services.discovery.sources.m365 import M365MailSource

        return M365MailSource
    if kind in ("sharepoint", "onedrive"):
        from app.services.discovery.sources.m365 import M365DriveSource

        return M365DriveSource
    if kind == "jira":
        from app.services.discovery.sources.jira import JiraSource

        return JiraSource
    if kind == "fs":
        from app.services.discovery.sources.filesystem import FilesystemSource

        return FilesystemSource
    if kind == "gmail":
        from app.services.discovery.sources.gmail import GmailSource

        return GmailSource
    raise SourceError(f"Tipo de fuente desconocido: {kind}")


SOURCE_LABELS = {
    "m365_mail": "Correo de Microsoft 365",
    "sharepoint": "SharePoint",
    "onedrive": "OneDrive",
    "jira": "Jira",
    "fs": "Carpetas de red",
    "gmail": "Gmail",
    "demo": "Demostración (datos ficticios)",
}

__all__ = ["BaseSource", "FetchResult", "RawEvent", "RawItem", "SourceError", "source_class", "SOURCE_LABELS"]
