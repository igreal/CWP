"""Microsoft 365 vía Graph, con permisos de aplicación (client credentials).

- Correo (``m365_mail``): ``/users/{buzón}/mailFolders/{carpeta}/messages/delta``. Con nivel
  ``metadatos`` basta ``Mail.ReadBasic.All`` (sin cuerpo ni adjuntos). Con ``muestra`` o
  ``contenido`` se piden los metadatos de los adjuntos y un extracto del cuerpo (``Mail.Read``,
  limitado al grupo del piloto con una Application Access Policy).
- SharePoint / OneDrive (``sharepoint`` / ``onedrive``): ``/drives/{drive}/root/delta`` sobre los
  sitios concedidos con ``Sites.Selected``; versiones de cada fichero cambiado.

El mismo correo aparece en el buzón del remitente y en el del destinatario: el identificador
externo es ``internetMessageId``, así que la ingesta lo deduplica.
"""
from __future__ import annotations

import re
import time
from typing import Any, Optional

import httpx

from app.core.config import settings
from app.services.discovery.common import parse_ts
from app.services.discovery.sources.base import BaseSource, FetchResult, RawEvent, RawItem, SourceError
from app.services.discovery.sources.credentials import M365, get_credentials

GRAPH = "https://graph.microsoft.com/v1.0"
REPLY_RE = re.compile(r"^\s*(re|rv|fw|fwd|res)\s*:", re.I)
FORWARD_RE = re.compile(r"^\s*(rv|fw|fwd)\s*:", re.I)

_token_cache: dict[str, tuple[float, str]] = {}


def app_token(creds: dict[str, Any]) -> str:
    key = f"{creds['tenant_id']}:{creds['client_id']}"
    hit = _token_cache.get(key)
    if hit and hit[0] > time.time() + 60:
        return hit[1]
    url = f"https://login.microsoftonline.com/{creds['tenant_id']}/oauth2/v2.0/token"
    try:
        r = httpx.post(url, data={
            "client_id": creds["client_id"],
            "client_secret": creds["client_secret"],
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        }, timeout=settings.SPIDER_HTTP_TIMEOUT_S)
    except httpx.HTTPError as exc:
        raise SourceError(f"No se pudo contactar con Microsoft Entra ID: {exc}") from exc
    if r.status_code != 200:
        raise SourceError(f"Microsoft Entra ID rechazó las credenciales ({r.status_code}): {r.text[:200]}")
    data = r.json()
    _token_cache[key] = (time.time() + int(data.get("expires_in", 3600)), data["access_token"])
    return data["access_token"]


class _Graph:
    def __init__(self, creds: dict[str, Any]):
        self.creds = creds
        self.client = httpx.Client(timeout=settings.SPIDER_HTTP_TIMEOUT_S)

    def get(self, url: str, params: Optional[dict] = None) -> dict[str, Any]:
        full = url if url.startswith("http") else GRAPH + url
        for attempt in range(4):
            r = self.client.get(full, params=params, headers={"Authorization": f"Bearer {app_token(self.creds)}",
                                                                "Prefer": 'outlook.body-content-type="text"'})
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(min(30, int(r.headers.get("Retry-After", "2")) * (attempt + 1)))
                continue
            if r.status_code == 403:
                raise SourceError(f"Graph denegó el acceso a {url.split('?')[0]}: revisa los permisos de la aplicación")
            if r.status_code == 404:
                raise SourceError(f"Graph no encuentra {url.split('?')[0]}")
            if r.status_code >= 400:
                raise SourceError(f"Graph respondió {r.status_code}: {r.text[:200]}")
            return r.json()
        raise SourceError("Graph sigue limitando las peticiones (429); se reintentará en la próxima sincronización")

    def close(self) -> None:
        self.client.close()


def _addr(obj: Optional[dict]) -> tuple[Optional[str], Optional[str]]:
    ea = (obj or {}).get("emailAddress") or {}
    return (ea.get("address") or "").lower() or None, ea.get("name")


class M365MailSource(BaseSource):
    kind = "m365_mail"
    SELECT = ("id,internetMessageId,subject,from,toRecipients,ccRecipients,sentDateTime,receivedDateTime,"
              "conversationId,hasAttachments,parentFolderId,isDraft,inferenceClassification")

    def _creds(self) -> dict[str, Any]:
        creds = get_credentials(self.db, M365)
        if not creds:
            raise SourceError("Microsoft 365 no está conectado: Descubrimiento → Integraciones")
        return creds

    def check(self) -> dict[str, Any]:
        g = _Graph(self._creds())
        try:
            mb = (self.config.get("buzones") or [None])[0]
            if mb:
                g.get(f"/users/{mb}/mailFolders/inbox", {"$select": "id,totalItemCount"})
            return {"ok": True}
        finally:
            g.close()

    def fetch(self, cursor: dict[str, Any], limit: int) -> FetchResult:
        mailboxes = [m for m in (self.config.get("buzones") or []) if m]
        folders = self.config.get("carpetas") or ["inbox", "sentitems"]
        if not mailboxes:
            raise SourceError("La fuente de correo no tiene buzones configurados")
        g = _Graph(self._creds())
        items: list[RawItem] = []
        new_cursor = dict(cursor)
        more = False
        try:
            for mb in mailboxes:
                for folder in folders:
                    ck = f"{mb}|{folder}"
                    url = new_cursor.get(ck) or f"/users/{mb}/mailFolders/{folder}/messages/delta"
                    params = None if new_cursor.get(ck) else {"$select": self.SELECT, "$top": "100"}
                    while url:
                        page = g.get(url, params)
                        params = None
                        for m in page.get("value", []):
                            if m.get("@removed") or m.get("isDraft"):
                                continue
                            items.extend(self._message(g, mb, folder, m))
                        if page.get("@odata.nextLink"):
                            url = page["@odata.nextLink"]
                            new_cursor[ck] = url  # se puede retomar a mitad
                            if len(items) >= limit:
                                more = True
                                break
                        else:
                            new_cursor[ck] = page.get("@odata.deltaLink") or url
                            url = None
                    if more:
                        break
                if more:
                    break
        finally:
            g.close()
        return FetchResult(items=items, cursor=new_cursor, more=more)

    def _message(self, g: _Graph, mailbox: str, folder: str, m: dict[str, Any]) -> list[RawItem]:
        sender, sender_name = _addr(m.get("from"))
        to = [a for a in (_addr(r)[0] for r in (m.get("toRecipients") or []) + (m.get("ccRecipients") or [])) if a]
        subject = m.get("subject") or ""
        ts = parse_ts(m.get("sentDateTime") or m.get("receivedDateTime"))
        if ts is None:
            return []
        action = "reenvia" if FORWARD_RE.match(subject) else "responde" if REPLY_RE.match(subject) else "envia"
        ext = (m.get("internetMessageId") or m["id"]).strip("<>")
        item = RawItem(
            external_id=ext, kind="email", title=subject, mailbox=mailbox, folder=folder, location_kind="bandeja",
            thread_key=m.get("conversationId"), created=ts, modified=ts,
            meta={"has_attachments": bool(m.get("hasAttachments")),
                  "clasificacion_outlook": m.get("inferenceClassification")},
            events=[RawEvent(ts=ts, action=action, actor_email=sender, actor_name=sender_name, recipients=to)],
        )
        out = [item]
        if self.wants_content:
            try:
                body = g.get(f"/users/{mailbox}/messages/{m['id']}", {"$select": "body,internetMessageHeaders"})
                item.text = ((body.get("body") or {}).get("content") or "")[:4000]
                headers = {h.get("name", "").lower(): h.get("value") for h in body.get("internetMessageHeaders") or []}
                item.meta["headers"] = {
                    "auto_submitted": headers.get("auto-submitted"),
                    "list_unsubscribe": bool(headers.get("list-unsubscribe")),
                    "sensitivity": headers.get("sensitivity"),
                }
                item.urls = re.findall(r"https://[\w.-]+\.sharepoint\.com/[^\s\"'<>]+", item.text or "")
                if m.get("hasAttachments"):
                    atts = g.get(f"/users/{mailbox}/messages/{m['id']}/attachments",
                                 {"$select": "id,name,contentType,size"})
                    for a in atts.get("value", []):
                        out.append(RawItem(
                            external_id=f"{ext}:{a.get('id')}", kind="adjunto", title=a.get("name"),
                            mime=a.get("contentType"), size=a.get("size"), parent_external_id=ext,
                            thread_key=item.thread_key, location_kind="bandeja", created=ts, modified=ts,
                            # Sin descargar el binario: hash estable a partir de nombre y tamaño
                            content_hash=f"meta:{(a.get('name') or '').lower()}:{a.get('size')}",
                            events=[RawEvent(ts=ts, action="envia", actor_email=sender, recipients=to)],
                        ))
            except SourceError:
                pass  # sin Mail.Read: se queda en metadatos
        return out


class M365DriveSource(BaseSource):
    """SharePoint (sitios) u OneDrive (usuarios). Config: {sitios: [site-id|url], usuarios: [upn], max_versiones}."""

    kind = "sharepoint"

    def _creds(self) -> dict[str, Any]:
        creds = get_credentials(self.db, M365)
        if not creds:
            raise SourceError("Microsoft 365 no está conectado: Descubrimiento → Integraciones")
        return creds

    def _drives(self, g: _Graph) -> list[tuple[str, str]]:
        out = []
        for site in self.config.get("sitios") or []:
            sid = site
            if site.startswith("http"):
                m = re.match(r"https://([^/]+)(/sites/[^/?#]+)", site)
                if not m:
                    raise SourceError(f"URL de sitio no válida: {site}")
                sid = g.get(f"/sites/{m.group(1)}:{m.group(2)}", {"$select": "id"})["id"]
            for d in g.get(f"/sites/{sid}/drives", {"$select": "id,name"}).get("value", []):
                out.append((d["id"], f"sitio:{site}/{d.get('name')}"))
        for upn in self.config.get("usuarios") or []:
            d = g.get(f"/users/{upn}/drive", {"$select": "id"})
            out.append((d["id"], f"onedrive:{upn}"))
        return out

    def check(self) -> dict[str, Any]:
        g = _Graph(self._creds())
        try:
            return {"ok": True, "unidades": len(self._drives(g))}
        finally:
            g.close()

    def fetch(self, cursor: dict[str, Any], limit: int) -> FetchResult:
        g = _Graph(self._creds())
        items: list[RawItem] = []
        new_cursor = dict(cursor)
        more = False
        max_versions = int(self.config.get("max_versiones", 50))
        try:
            for drive_id, label in self._drives(g):
                url = new_cursor.get(drive_id) or f"/drives/{drive_id}/root/delta"
                while url:
                    page = g.get(url)
                    for it in page.get("value", []):
                        if it.get("deleted") or "file" not in it:
                            continue
                        items.append(self._item(g, drive_id, label, it, max_versions))
                    if page.get("@odata.nextLink"):
                        url = page["@odata.nextLink"]
                        new_cursor[drive_id] = url
                        if len(items) >= limit:
                            more = True
                            break
                    else:
                        new_cursor[drive_id] = page.get("@odata.deltaLink") or url
                        url = None
                if more:
                    break
        finally:
            g.close()
        return FetchResult(items=items, cursor=new_cursor, more=more)

    def _item(self, g: _Graph, drive_id: str, label: str, it: dict[str, Any], max_versions: int) -> RawItem:
        created = parse_ts(it.get("createdDateTime"))
        modified = parse_ts(it.get("lastModifiedDateTime"))
        creator = ((it.get("createdBy") or {}).get("user") or {})
        modifier = ((it.get("lastModifiedBy") or {}).get("user") or {})
        path = ((it.get("parentReference") or {}).get("path") or "").split("root:", 1)[-1] + "/" + (it.get("name") or "")
        low = path.lower()
        location = "temporal" if any(s in low for s in ("/tmp", "/temp", "borrador", "/drafts")) else (
            "proyecto" if "/proyectos/" in low or "/projects/" in low else "biblioteca")
        events: list[RawEvent] = []
        if created:
            events.append(RawEvent(ts=created, action="crea", actor_email=(creator.get("email") or "").lower() or None,
                                   actor_name=creator.get("displayName")))
        editors: list[str] = []
        versions = 1
        try:
            vs = g.get(f"/drives/{drive_id}/items/{it['id']}/versions", {"$top": str(max_versions)}).get("value", [])
            versions = max(1, len(vs))
            for v in vs:
                user = ((v.get("lastModifiedBy") or {}).get("user") or {})
                ts = parse_ts(v.get("lastModifiedDateTime"))
                mail = (user.get("email") or "").lower() or None
                if mail and mail not in editors:
                    editors.append(mail)
                if ts and ts != created:
                    events.append(RawEvent(ts=ts, action="versiona", actor_email=mail, actor_name=user.get("displayName")))
        except SourceError:
            if modified and modified != created:
                events.append(RawEvent(ts=modified, action="edita",
                                       actor_email=(modifier.get("email") or "").lower() or None,
                                       actor_name=modifier.get("displayName")))
        hashes = (it.get("file") or {}).get("hashes") or {}
        return RawItem(
            external_id=f"{drive_id}:{it['id']}", kind="fichero", title=it.get("name"), path=f"{label}{path}",
            url=it.get("webUrl"), mime=(it.get("file") or {}).get("mimeType"), size=it.get("size"),
            content_hash=hashes.get("sha256Hash") or hashes.get("quickXorHash"), version_count=versions,
            editors=editors, location_kind=location, created=created, modified=modified,
            meta={"sensibilidad": ((it.get("sensitivityLabel") or {}).get("displayName"))},
            events=events,
        )
