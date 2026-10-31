"""Jira (Cloud con email + API token, o Data Center con token personal).

Lee las incidencias de los proyectos de la campaña ordenadas por ``updated``, con su changelog
(transiciones y asignaciones), comentarios y adjuntos. El cursor es la última fecha de
actualización vista; como el changelog se relee entero, la ingesta deduplica los eventos.
"""
from __future__ import annotations

import base64
import time
from datetime import datetime, timedelta
from typing import Any, Optional

import httpx

from app.core.config import settings
from app.services.discovery.common import parse_ts
from app.services.discovery.sources.base import BaseSource, FetchResult, RawEvent, RawItem, SourceError
from app.services.discovery.sources.credentials import JIRA, get_credentials

FIELDS = "summary,status,created,updated,reporter,assignee,issuetype,attachment,comment,labels,project"


class JiraSource(BaseSource):
    kind = "jira"

    def _client(self) -> tuple[httpx.Client, dict[str, Any]]:
        creds = get_credentials(self.db, JIRA)
        if not creds:
            raise SourceError("Jira no está conectado: Descubrimiento → Integraciones")
        headers = {"Accept": "application/json"}
        if creds.get("pat"):
            headers["Authorization"] = f"Bearer {creds['pat']}"
        else:
            raw = f"{creds.get('email', '')}:{creds.get('api_token', '')}".encode()
            headers["Authorization"] = "Basic " + base64.b64encode(raw).decode()
        from app.utils.outbound_url import validate_outbound_url

        try:
            base = validate_outbound_url(str(creds["base_url"]).rstrip("/"),
                                         allow_hosts={"atlassian.net"})
        except ValueError as exc:
            raise SourceError(f"URL de Jira rechazada: {exc}") from exc
        return httpx.Client(base_url=base, headers=headers, timeout=settings.SPIDER_HTTP_TIMEOUT_S), creds

    def _get(self, c: httpx.Client, path: str, params: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(4):
            try:
                r = c.get(path, params=params)
            except httpx.HTTPError as exc:
                raise SourceError(f"No se pudo contactar con Jira: {exc}") from exc
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(min(30, int(r.headers.get("Retry-After", "2")) * (attempt + 1)))
                continue
            if r.status_code in (401, 403):
                raise SourceError("Jira rechazó las credenciales o no da acceso a los proyectos de la campaña")
            if r.status_code >= 400:
                raise SourceError(f"Jira respondió {r.status_code}: {r.text[:200]}")
            return r.json()
        raise SourceError("Jira sigue limitando las peticiones (429)")

    def check(self) -> dict[str, Any]:
        c, creds = self._client()
        try:
            api = "3" if not creds.get("pat") else "2"
            me = self._get(c, f"/rest/api/{api}/myself", {})
            return {"ok": True, "cuenta": me.get("displayName")}
        finally:
            c.close()

    def fetch(self, cursor: dict[str, Any], limit: int) -> FetchResult:
        projects = [p for p in (self.config.get("proyectos") or []) if p]
        if not projects:
            raise SourceError("La fuente de Jira no tiene proyectos configurados")
        since = cursor.get("updated")
        if not since:
            ventana = (self.campaign.scope or {}).get("ventana") or {}
            since = ventana.get("desde") or (datetime.utcnow() - timedelta(days=180)).strftime("%Y-%m-%d")
        jql = f"project in ({','.join(projects)}) AND updated >= \"{since[:16].replace('T', ' ')}\""
        if self.config.get("jql_extra"):
            jql += f" AND ({self.config['jql_extra']})"
        jql += " ORDER BY updated ASC"
        c, creds = self._client()
        items: list[RawItem] = []
        last = since
        more = False
        try:
            cloud = not creds.get("pat")
            token: Optional[str] = cursor.get("next_page") if cursor.get("jql") == jql else None
            start_at = 0
            while True:
                if cloud:
                    params = {"jql": jql, "fields": FIELDS, "expand": "changelog", "maxResults": 100}
                    if token:
                        params["nextPageToken"] = token
                    page = self._get(c, "/rest/api/3/search/jql", params)
                else:
                    page = self._get(c, "/rest/api/2/search", {"jql": jql, "fields": FIELDS, "expand": "changelog",
                                                               "maxResults": 100, "startAt": start_at})
                issues = page.get("issues") or []
                for issue in issues:
                    items.extend(self._issue(c, issue, creds))
                    up = (issue.get("fields") or {}).get("updated")
                    if up:
                        last = up
                token = page.get("nextPageToken")
                start_at += len(issues)
                done = (not issues) or (cloud and not token) or (not cloud and start_at >= int(page.get("total", 0)))
                if done:
                    break
                if len(items) >= limit:
                    more = True
                    break
        finally:
            c.close()
        ts = parse_ts(last)
        new_cursor = {"updated": ts.strftime("%Y-%m-%dT%H:%M") if ts else since}
        if more:
            new_cursor.update({"jql": jql, "next_page": token, "updated": since})
        return FetchResult(items=items, cursor=new_cursor, more=more)

    def _issue(self, c: httpx.Client, issue: dict[str, Any], creds: dict[str, Any]) -> list[RawItem]:
        f = issue.get("fields") or {}
        key = issue.get("key")
        base = str(creds["base_url"]).rstrip("/")

        def who(u: Optional[dict]) -> tuple[Optional[str], Optional[str]]:
            u = u or {}
            return (u.get("emailAddress") or "").lower() or (f"{u.get('accountId')}@jira" if u.get("accountId") else None), \
                u.get("displayName")

        created = parse_ts(f.get("created"))
        rep, rep_name = who(f.get("reporter"))
        status_name = (f.get("status") or {}).get("name")
        events = [RawEvent(ts=created, action="crea", actor_email=rep, actor_name=rep_name)] if created else []
        first_status = None
        for h in ((issue.get("changelog") or {}).get("histories") or []):
            ts = parse_ts(h.get("created"))
            author, author_name = who(h.get("author"))
            for it in h.get("items") or []:
                if it.get("field") == "status":
                    first_status = first_status or it.get("fromString")
                    events.append(RawEvent(ts=ts, action="transiciona", actor_email=author, actor_name=author_name,
                                           meta={"de": it.get("fromString"), "a": it.get("toString")}))
                elif it.get("field") == "assignee":
                    events.append(RawEvent(ts=ts, action="asigna", actor_email=author, actor_name=author_name,
                                           meta={"a": "asignada"}))
        if events and events[0].action == "crea":
            events[0].meta = {"a": first_status or status_name}
        out = [RawItem(
            external_id=f"jira:{key}", kind="issue", title=f"{key} {f.get('summary') or ''}".strip(),
            url=f"{base}/browse/{key}", location_kind="sistema", created=created, modified=parse_ts(f.get("updated")),
            meta={"estado": status_name, "proyecto": (f.get("project") or {}).get("key"),
                  "tipo": (f.get("issuetype") or {}).get("name"), "etiquetas": f.get("labels") or []},
            events=[e for e in events if e.ts],
        )]
        for a in f.get("attachment") or []:
            ts = parse_ts(a.get("created"))
            author, _ = who(a.get("author"))
            out.append(RawItem(
                external_id=f"jira:{key}:att:{a.get('id')}", kind="adjunto", title=a.get("filename"),
                mime=a.get("mimeType"), size=a.get("size"), parent_external_id=f"jira:{key}",
                content_hash=f"meta:{(a.get('filename') or '').lower()}:{a.get('size')}", location_kind="sistema",
                created=ts, modified=ts, events=[RawEvent(ts=ts, action="crea", actor_email=author)] if ts else [],
            ))
        for cm in ((f.get("comment") or {}).get("comments") or []):
            ts = parse_ts(cm.get("created"))
            author, _ = who(cm.get("author"))
            out.append(RawItem(
                external_id=f"jira:{key}:c:{cm.get('id')}", kind="comentario", title=f"Comentario en {key}",
                parent_external_id=f"jira:{key}", location_kind="sistema", created=ts, modified=ts,
                events=[RawEvent(ts=ts, action="comenta", actor_email=author)] if ts else [],
            ))
        return out
