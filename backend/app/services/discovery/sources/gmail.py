"""Gmail para empresas en Google Workspace (reutiliza la conexión de Google de la empresa).

Solo cabeceras (``format=metadata``): asunto, remitente, destinatarios, fecha, hilo y cabeceras
de envío automático. El cursor es la fecha del último mensaje leído.
"""
from __future__ import annotations

import re
from email.utils import getaddresses, parsedate_to_datetime
from typing import Any

import httpx

from app.core.config import settings
from app.services.discovery.sources.base import BaseSource, FetchResult, RawEvent, RawItem, SourceError

API = "https://gmail.googleapis.com/gmail/v1/users/me"
HEADERS = ["Subject", "From", "To", "Cc", "Date", "Message-ID", "Auto-Submitted", "List-Unsubscribe"]
REPLY_RE = re.compile(r"^\s*(re|rv|fw|fwd|res)\s*:", re.I)
FORWARD_RE = re.compile(r"^\s*(rv|fw|fwd)\s*:", re.I)


class GmailSource(BaseSource):
    kind = "gmail"

    def _token(self) -> str:
        from app.services.integration_service import google_access_token

        tok = google_access_token(self.db)
        if not tok:
            raise SourceError("Google no está conectado: Empresa → Integraciones → Google")
        return tok

    def check(self) -> dict[str, Any]:
        r = httpx.get(f"{API}/profile", headers={"Authorization": f"Bearer {self._token()}"},
                      timeout=settings.SPIDER_HTTP_TIMEOUT_S)
        if r.status_code != 200:
            raise SourceError(f"Gmail respondió {r.status_code}")
        return {"ok": True, "cuenta": r.json().get("emailAddress")}

    def fetch(self, cursor: dict[str, Any], limit: int) -> FetchResult:
        headers = {"Authorization": f"Bearer {self._token()}"}
        after = int(cursor.get("after") or 0)
        q = self.config.get("consulta") or ""
        if after:
            q = f"{q} after:{after}".strip()
        items: list[RawItem] = []
        newest = after
        page_token = None
        with httpx.Client(timeout=settings.SPIDER_HTTP_TIMEOUT_S, headers=headers) as c:
            while len(items) < limit:
                params: dict[str, Any] = {"maxResults": 100, "q": q}
                if page_token:
                    params["pageToken"] = page_token
                r = c.get(f"{API}/messages", params=params)
                if r.status_code != 200:
                    raise SourceError(f"Gmail respondió {r.status_code}: {r.text[:200]}")
                data = r.json()
                for ref in data.get("messages") or []:
                    m = c.get(f"{API}/messages/{ref['id']}",
                              params=[("format", "metadata")] + [("metadataHeaders", h) for h in HEADERS]).json()
                    item = self._message(m)
                    if item:
                        items.append(item)
                        newest = max(newest, int(int(m.get("internalDate", "0")) / 1000))
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
        return FetchResult(items=items, cursor={"after": newest}, more=bool(page_token))

    def _message(self, m: dict[str, Any]) -> RawItem | None:
        hs = {h["name"].lower(): h["value"] for h in (m.get("payload") or {}).get("headers") or []}
        try:
            ts = parsedate_to_datetime(hs.get("date")).replace(tzinfo=None) if hs.get("date") else None
        except (TypeError, ValueError):
            ts = None
        if ts is None:
            return None
        sender = (getaddresses([hs.get("from", "")]) or [("", "")])[0]
        to = [a.lower() for _, a in getaddresses([hs.get("to", ""), hs.get("cc", "")]) if a]
        subject = hs.get("subject") or ""
        action = "reenvia" if FORWARD_RE.match(subject) else "responde" if REPLY_RE.match(subject) else "envia"
        return RawItem(
            external_id=(hs.get("message-id") or m["id"]).strip("<>"), kind="email", title=subject,
            mailbox="me", folder=",".join(m.get("labelIds") or []), location_kind="bandeja",
            thread_key=m.get("threadId"), created=ts, modified=ts,
            meta={"headers": {"auto_submitted": hs.get("auto-submitted"),
                              "list_unsubscribe": bool(hs.get("list-unsubscribe"))}},
            events=[RawEvent(ts=ts, action=action, actor_email=(sender[1] or "").lower() or None,
                             actor_name=sender[0] or None, recipients=to)],
        )
