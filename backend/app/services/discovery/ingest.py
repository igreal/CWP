"""Ingesta: de elementos normalizados a artefactos, eventos, actores seudonimizados y enlaces.

Garantías:
- **Exclusiones** antes de guardar nada: buzones y rutas excluidos, etiquetas de sensibilidad y
  asuntos privados (siempre, aunque la campaña no los liste).
- **Sin contenido** en el event store: los textos solo se guardan aparte con nivel ≥ muestra.
- **Seudónimos**: el correo se guarda cifrado en ``discovery_actor_keys``; el resto de tablas
  solo ven ``A-0042``.
- **Idempotente**: reprocesar el mismo elemento no duplica artefactos ni eventos.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import encrypt_str
from app.core.logger import get_logger
from app.core.tenancy import require_tenant_id
from app.models.discovery import (
    CONTENT_METADATA,
    DiscoveryActor,
    DiscoveryActorKey,
    DiscoveryArtifact,
    DiscoveryCampaign,
    DiscoveryEvent,
    DiscoveryLink,
    DiscoverySource,
)
from app.services.discovery.common import (
    PRIVATE_SUBJECT_RE,
    actor_hash,
    compile_keys,
    email_domain,
    find_keys,
    redact,
)
from app.services.discovery.sources import RawItem, SourceError, source_class

logger = get_logger(__name__)

SYSTEM_LOCALPARTS = {"noreply", "no-reply", "donotreply", "do-not-reply", "notifications", "notification",
                     "jira", "mailer-daemon", "postmaster", "bounce", "alertas", "alerts", "newsletter"}
NOISE_SUBJECT_RE = re.compile(r"^\s*(\[jira\]|respuesta autom[aá]tica|automatic reply|fuera de la oficina|out of office)",
                              re.I)


# ─────────────────────────── exclusiones y ruido ───────────────────────────


def exclusion_reason(item: RawItem, scope: dict[str, Any]) -> Optional[str]:
    exc = (scope or {}).get("exclusiones") or {}
    mailbox = (item.mailbox or "").lower()
    if mailbox and mailbox in {m.lower() for m in exc.get("buzones") or []}:
        return "buzon_excluido"
    path = (item.path or "").lower()
    for prefix in exc.get("rutas") or []:
        if prefix and path.startswith(prefix.lower()):
            return "ruta_excluida"
    label = str((item.meta or {}).get("sensibilidad") or ((item.meta or {}).get("headers") or {}).get("sensitivity") or "")
    if label and label.lower() in {s.lower() for s in exc.get("etiquetas_sensibilidad") or ["confidencial",
                                                                                              "private", "personal"]}:
        return "etiqueta_sensibilidad"
    title = item.title or ""
    if item.kind == "email" and PRIVATE_SUBJECT_RE.search(title):
        return "asunto_privado"
    for rx in exc.get("asuntos_regex") or []:
        try:
            if re.search(rx, title, re.I):
                return "asunto_excluido"
        except re.error:
            continue
    return None


def noise_reason(item: RawItem) -> Optional[str]:
    headers = (item.meta or {}).get("headers") or {}
    auto = str(headers.get("auto_submitted") or "").lower()
    if auto and auto != "no":
        return "envio_automatico"
    if headers.get("list_unsubscribe"):
        return "lista_distribucion"
    if item.kind == "email":
        sender = (item.events[0].actor_email if item.events else "") or ""
        local = sender.split("@", 1)[0].lower()
        if local in SYSTEM_LOCALPARTS:
            return "remitente_sistema"
        if NOISE_SUBJECT_RE.search(item.title or ""):
            return "notificacion"
    return None


# ─────────────────────────── actores ───────────────────────────


class ActorResolver:
    """Caché de actores de una ingesta: correo → DiscoveryActor (seudónimo, puesto, unidad)."""

    def __init__(self, db: Session, campaign: DiscoveryCampaign):
        from app.models.org import OrgPerson, OrgPosition

        self.db = db
        self.tid = require_tenant_id()
        self.cache: dict[str, DiscoveryActor] = {}
        self.people: dict[str, tuple[Optional[str], Optional[str]]] = {}
        units = {p.id: p.unit_id for p in db.query(OrgPosition).all()}
        for person in db.query(OrgPerson).filter(OrgPerson.email.isnot(None)).all():
            self.people[person.email.strip().lower()] = (person.position_id, units.get(person.position_id))
        scope = campaign.scope or {}
        internal = {d.lower() for d in scope.get("dominios_internos") or []}
        if not internal:
            internal = {email_domain(e) for e in self.people if email_domain(e)}
        self.internal = internal
        self.next_no = (db.query(func.count(DiscoveryActor.id)).scalar() or 0) + 1

    def kind_of(self, email: str) -> str:
        local = email.split("@", 1)[0]
        dom = email_domain(email) or ""
        if local in SYSTEM_LOCALPARTS or local.startswith("dw-") or dom.endswith(".local") and local == "sistema":
            return "sistema"
        if not self.internal or dom in self.internal or dom.endswith("ficheros.local") or dom == "jira":
            return "interno"
        return "externo"

    def get(self, email: Optional[str], name: Optional[str], ts: Optional[datetime]) -> Optional[DiscoveryActor]:
        if not email:
            return None
        email = email.strip().lower()
        actor = self.cache.get(email)
        if actor is None:
            h = actor_hash(self.tid, email)
            actor = self.db.query(DiscoveryActor).filter(DiscoveryActor.actor_hash == h).first()
            if actor is None:
                pos, unit = self.people.get(email, (None, None))
                actor = DiscoveryActor(pseudonym=f"A-{self.next_no:04d}", actor_hash=h, kind=self.kind_of(email),
                                       domain=email_domain(email), position_id=pos, unit_id=unit, n_events=0,
                                       first_seen=ts, last_seen=ts)
                self.next_no += 1
                self.db.add(actor)
                self.db.flush()
                self.db.add(DiscoveryActorKey(actor_id=actor.id, email_enc=encrypt_str(email),
                                              display_enc=encrypt_str(name) if name else None))
            self.cache[email] = actor
        if ts is not None:
            actor.first_seen = min(actor.first_seen or ts, ts)
            actor.last_seen = max(actor.last_seen or ts, ts)
        return actor


def remap_actor_positions(db: Session) -> int:
    """Tras cambiar el organigrama: vuelve a asignar puesto y unidad a los actores ya vistos."""
    from app.models.discovery import DiscoveryActorKey
    from app.models.org import OrgPerson, OrgPosition
    from app.core.crypto import decrypt_str

    units = {p.id: p.unit_id for p in db.query(OrgPosition).all()}
    people = {p.email.strip().lower(): p.position_id for p in db.query(OrgPerson).filter(OrgPerson.email.isnot(None))}
    n = 0
    for key in db.query(DiscoveryActorKey).all():
        email = (decrypt_str(key.email_enc) or "").lower()
        actor = db.get(DiscoveryActor, key.actor_id)
        pos = people.get(email)
        if actor is not None and pos and actor.position_id != pos:
            actor.position_id, actor.unit_id = pos, units.get(pos)
            n += 1
    db.flush()
    return n


# ─────────────────────────── ingesta de un lote ───────────────────────────


def _content_dir(campaign_id: str) -> Optional[Path]:
    root = (settings.LOCAL_STORAGE_ROOT or "").strip()
    if not root:
        return None
    return Path(root) / "spider" / "t" / require_tenant_id() / str(campaign_id)


def _save_sample(campaign: DiscoveryCampaign, artifact: DiscoveryArtifact, text: str) -> Optional[str]:
    from app.services.pii_policy import mask_person_patterns_in_text

    d = _content_dir(campaign.id)
    if d is None or not text:
        return None
    d.mkdir(parents=True, exist_ok=True)
    limit = 1500 if campaign.content_level == "muestra" else 8000
    path = d / f"{artifact.id}.txt"
    path.write_text(mask_person_patterns_in_text(text[:limit]), encoding="utf-8")
    return str(path)


def ingest_items(db: Session, campaign: DiscoveryCampaign, source: DiscoverySource,
                 items: list[RawItem]) -> dict[str, int]:
    scope = campaign.scope or {}
    patterns = compile_keys(scope)
    actors = ActorResolver(db, campaign)
    stats = defaultdict(int)
    by_ext: dict[str, DiscoveryArtifact] = {}
    pending_links: list[tuple[str, str, str]] = []  # (from_ext, to_ext | url, kind)

    for item in items:
        reason = exclusion_reason(item, scope)
        if reason:
            stats["excluidos"] += 1
            stats[f"excluidos_{reason}"] += 1
            continue
        art = (db.query(DiscoveryArtifact)
               .filter(DiscoveryArtifact.campaign_id == campaign.id, DiscoveryArtifact.external_id == item.external_id)
               .first())
        is_new = art is None
        if is_new:
            art = DiscoveryArtifact(campaign_id=campaign.id, source_id=source.id, external_id=item.external_id,
                                    kind=item.kind)
            db.add(art)
        art.title = redact(item.title)
        art.path = (item.path or None) and item.path[:800]
        art.url = (item.url or None) and item.url[:800]
        art.mime = item.mime
        art.size = item.size
        art.content_hash = item.content_hash or art.content_hash
        art.version_count = max(art.version_count or 1, item.version_count or 1)
        art.location_kind = item.location_kind or art.location_kind
        art.thread_key = item.thread_key or art.thread_key
        art.first_seen = min(filter(None, [art.first_seen, item.created])) if (art.first_seen or item.created) else None
        art.last_modified = max(filter(None, [art.last_modified, item.modified])) if (art.last_modified or item.modified) else None
        text_for_keys = item.text if campaign.content_level != CONTENT_METADATA else None
        keys = find_keys(patterns, item.title, item.path, text_for_keys)
        art.keys = sorted(set(art.keys or []) | set(keys))
        meta = dict(art.meta or {})
        meta.update({k: v for k, v in (item.meta or {}).items() if k not in ("headers",)})
        noise = noise_reason(item)
        if noise:
            meta["ruido"] = noise
        if item.mailbox:
            meta["buzon_tipo"] = "compartido" if not actors.people.get(item.mailbox.lower()) else "personal"
        art.meta = meta
        db.flush()
        by_ext[item.external_id] = art
        stats["artefactos_nuevos" if is_new else "artefactos_actualizados"] += 1

        existing = {(e.ts, e.action, e.actor_id) for e in db.query(DiscoveryEvent.ts, DiscoveryEvent.action,
                                                                    DiscoveryEvent.actor_id)
                    .filter(DiscoveryEvent.artifact_id == art.id).all()} if not is_new else set()
        editors = set(item.editors or [])
        external_any = bool(art.external_audience)
        for ev in item.events:
            if ev.ts is None:
                continue
            actor = actors.get(ev.actor_email, ev.actor_name, ev.ts)
            recips = [actors.get(r, None, ev.ts) for r in ev.recipients or []]
            recips = [r for r in recips if r is not None]
            key = (ev.ts, ev.action, actor.id if actor else None)
            if key in existing:
                continue
            existing.add(key)
            external = bool(actor and actor.kind == "externo") or any(r.kind == "externo" for r in recips)
            external_any = external_any or external
            db.add(DiscoveryEvent(campaign_id=campaign.id, source_id=source.id, artifact_id=art.id, ts=ev.ts,
                                  actor_id=actor.id if actor else None, action=ev.action,
                                  recipients=[r.id for r in recips], external=external, meta=dict(ev.meta or {})))
            if actor is not None:
                actor.n_events = (actor.n_events or 0) + 1
            if ev.action in ("edita", "versiona", "crea") and ev.actor_email:
                editors.add(ev.actor_email.lower())
            stats["eventos"] += 1
        art.external_audience = external_any
        art.editor_count = max(art.editor_count or 1, len(editors) or 1)
        if item.text and campaign.content_level != CONTENT_METADATA:
            art.content_ref = _save_sample(campaign, art, item.text) or art.content_ref
        if item.parent_external_id:
            pending_links.append((item.external_id, item.parent_external_id, "adjunto_de"))
        if item.reply_to_external_id:
            pending_links.append((item.external_id, item.reply_to_external_id, "responde_a"))
        for url in item.urls or []:
            pending_links.append((item.external_id, url, "referencia_url"))
        if len(by_ext) % 500 == 0:
            db.flush()

    db.flush()
    stats["enlaces"] += _resolve_links(db, campaign, by_ext, pending_links)
    stats["enlaces"] += _hash_links(db, campaign, list(by_ext.values()))
    db.flush()
    return dict(stats)


def _find(db: Session, campaign: DiscoveryCampaign, by_ext: dict[str, DiscoveryArtifact], ref: str,
          kind: str) -> Optional[DiscoveryArtifact]:
    if ref in by_ext:
        return by_ext[ref]
    q = db.query(DiscoveryArtifact).filter(DiscoveryArtifact.campaign_id == campaign.id)
    if kind == "referencia_url":
        return q.filter(DiscoveryArtifact.url == ref[:800]).first()
    return q.filter(DiscoveryArtifact.external_id == ref).first()


def _add_link(db: Session, campaign: DiscoveryCampaign, a: DiscoveryArtifact, b: DiscoveryArtifact, kind: str,
              weight: float = 1.0) -> int:
    if a.id == b.id:
        return 0
    exists = (db.query(DiscoveryLink.id)
              .filter(DiscoveryLink.from_artifact_id == a.id, DiscoveryLink.to_artifact_id == b.id,
                      DiscoveryLink.kind == kind).first())
    if exists:
        return 0
    db.add(DiscoveryLink(campaign_id=campaign.id, from_artifact_id=a.id, to_artifact_id=b.id, kind=kind,
                         weight=weight))
    return 1


def _resolve_links(db: Session, campaign: DiscoveryCampaign, by_ext: dict[str, DiscoveryArtifact],
                   pending: list[tuple[str, str, str]]) -> int:
    n = 0
    for frm, to, kind in pending:
        a = by_ext.get(frm)
        b = _find(db, campaign, by_ext, to, kind)
        if a is None or b is None:
            continue
        if kind == "adjunto_de":
            a.parent_id = b.id
        n += _add_link(db, campaign, a, b, kind)
    return n


def _hash_links(db: Session, campaign: DiscoveryCampaign, arts: list[DiscoveryArtifact]) -> int:
    hashes = {a.content_hash for a in arts if a.content_hash}
    if not hashes:
        return 0
    groups: dict[str, list[DiscoveryArtifact]] = defaultdict(list)
    for a in (db.query(DiscoveryArtifact)
              .filter(DiscoveryArtifact.campaign_id == campaign.id, DiscoveryArtifact.content_hash.in_(list(hashes)))
              .order_by(DiscoveryArtifact.first_seen)):
        groups[a.content_hash].append(a)
    n = 0
    for same in groups.values():
        for later in same[1:]:
            n += _add_link(db, campaign, later, same[0], "mismo_hash")
    return n


# ─────────────────────────── sincronización ───────────────────────────


def sync_source(db: Session, campaign: DiscoveryCampaign, source: DiscoverySource,
                limit: Optional[int] = None) -> dict[str, Any]:
    limit = int(limit or settings.SPIDER_SYNC_MAX_ITEMS)
    reader = source_class(source.kind)(db, source, campaign)
    total: dict[str, int] = defaultdict(int)
    rounds = 0
    try:
        while True:
            rounds += 1
            res = reader.fetch(dict(source.cursor or {}), limit)
            st = ingest_items(db, campaign, source, res.items)
            for k, v in st.items():
                total[k] += v
            source.cursor = res.cursor
            source.items_seen = (source.items_seen or 0) + len(res.items)
            source.last_error = None
            source.status = "activa"
            db.commit()
            if not res.more or rounds >= 20:
                break
    except SourceError as exc:
        db.rollback()
        source = db.get(DiscoverySource, source.id)
        source.last_error = str(exc)[:2000]
        source.status = "error"
        source.last_sync_at = datetime.utcnow()
        db.commit()
        return {"ok": False, "fuente": source.name, "error": str(exc), **total}
    source.last_sync_at = datetime.utcnow()
    db.commit()
    return {"ok": True, "fuente": source.name, **total}


def refresh_campaign_counts(db: Session, campaign: DiscoveryCampaign) -> dict[str, Any]:
    from app.models.discovery import DiscoveryCase

    counts = dict(
        artefactos=db.query(func.count(DiscoveryArtifact.id)).filter(DiscoveryArtifact.campaign_id == campaign.id).scalar(),
        eventos=db.query(func.count(DiscoveryEvent.id)).filter(DiscoveryEvent.campaign_id == campaign.id).scalar(),
        actores=db.query(func.count(func.distinct(DiscoveryEvent.actor_id)))
        .filter(DiscoveryEvent.campaign_id == campaign.id).scalar(),
        casos=db.query(func.count(DiscoveryCase.id)).filter(DiscoveryCase.campaign_id == campaign.id).scalar(),
    )
    por_clase = dict(db.query(DiscoveryArtifact.clase, func.count(DiscoveryArtifact.id))
                     .filter(DiscoveryArtifact.campaign_id == campaign.id)
                     .group_by(DiscoveryArtifact.clase).all())
    counts["por_clase"] = {str(k or "sin_clasificar"): int(v) for k, v in por_clase.items()}
    stats = dict(campaign.stats or {})
    stats.update(counts)
    campaign.stats = stats
    return counts


def sync_campaign(db: Session, campaign: DiscoveryCampaign) -> list[dict[str, Any]]:
    results = []
    for source in list(campaign.sources):
        if source.status == "pausada":
            continue
        results.append(sync_source(db, campaign, source))
    campaign = db.get(DiscoveryCampaign, campaign.id)
    campaign.last_sync_at = datetime.utcnow()
    excl = sum(int(r.get("excluidos", 0)) for r in results)
    stats = dict(campaign.stats or {})
    stats["excluidos"] = int(stats.get("excluidos", 0)) + excl
    campaign.stats = stats
    refresh_campaign_counts(db, campaign)
    db.commit()
    return results
