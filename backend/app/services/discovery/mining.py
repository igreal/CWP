"""Reconstrucción de procesos: casos, actividades, variantes, conformidad y métricas por paso.

Sin dependencias de minería externas (pm4py es copyleft): el descubrimiento de variantes, el
grafo de transiciones y el alineamiento con el proceso oficial se implementan aquí.

1. **Casos**: componentes conexos del grafo de artefactos (enlaces, adjuntos, hilos y claves de
   correlación), cortados por huecos de más de ``ventana_caso_dias``. Los artefactos «hub»
   (producción tocada en muchos casos, p. ej. el Excel de control) no unen casos: sus eventos se
   **anclan por tiempo** al caso donde el mismo actor trabajó en los ±60 minutos.
2. **Proceso**: cada caso se asocia al proceso oficial más parecido (puestos de los carriles,
   vocabulario y estados del sistema). Los que no encajan forman grupos «no documentados».
3. **Actividades**: nombre de negocio por acción, sistema y puestos; se asocian a pasos oficiales
   por estado del sistema, por aprobación por correo del puesto aprobador y por vocabulario.
4. **Conformidad y métricas** por caso y por paso; se escriben en ``org_process_steps.medido``.
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Iterable, Optional
from xml.sax.saxutils import escape

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.discovery import (
    DiscoveryActivity,
    DiscoveryActor,
    DiscoveryArtifact,
    DiscoveryCampaign,
    DiscoveryCase,
    DiscoveryEvent,
    DiscoveryLink,
    DiscoverySource,
    DiscoveryVariant,
)
from app.services.discovery.common import median, norm, percentile, stems

HUB_MIN_EVENTS = 10
ANCHOR_WINDOW = timedelta(minutes=60)
RECIPIENT_WINDOW = timedelta(hours=3)
WORK_KINDS = {"tarea", "accion", "decision", "aprobacion", "espera"}
STOP_TITLE = {"re", "rv", "fw", "fwd", "res", "tu", "su", "por", "para", "con", "del", "las", "los", "una", "que",
              "contra", "sobre", "entre", "desde", "hasta", "segun", "mismo", "cada", "todo", "nos", "les", "this"}
SYSTEM_ALIASES = {
    "jira": "jira", "sharepoint": "sharepoint", "onedrive": "sharepoint", "teams": "sharepoint",
    "correo": "correo", "outlook": "correo", "email": "correo", "gmail": "correo", "ficheros": "ficheros",
    "carpetas": "ficheros", "red": "ficheros",
}


# ─────────────────────────── estructuras en memoria ───────────────────────────


@dataclass
class Ev:
    id: str
    ts: datetime
    artifact_id: str
    action: str
    actor_id: Optional[str]
    recipients: list[str]
    meta: dict[str, Any]
    anchored: bool = False


@dataclass
class Art:
    id: str
    kind: str
    title: str
    clase: Optional[str]
    keys: list[str]
    parent_id: Optional[str]
    thread_key: Optional[str]
    system: str
    url: Optional[str]
    events: list[Ev] = field(default_factory=list)


@dataclass
class ActorInfo:
    id: str
    kind: str
    position_id: Optional[str]
    unit_id: Optional[str]
    pos_code: str


@dataclass
class CaseData:
    key: str
    events: list[Ev]
    arts: set[str]
    process_id: Optional[str] = None
    cluster: Optional[str] = None
    score: float = 0.0


class UF:
    def __init__(self):
        self.p: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


# ─────────────────────────── utilidades de texto ───────────────────────────

KEY_RE = re.compile(r"\b[A-Z][A-Z0-9]{0,9}(?:-[A-Z0-9]+)*-\d+\b")


def title_words(title: str, drop: set[str] = frozenset()) -> set[str]:
    t = KEY_RE.sub(" ", title or "")
    out = set()
    for w in norm(t).split():
        if len(w) < 4 or w.isdigit() or w in STOP_TITLE:
            continue
        s = w[:5]
        if s not in drop:
            out.add(s)
    return out


def word_match(a: str, b: str) -> bool:
    """«pago» ~ «pagada», «aprobada» ~ «aprobación»: prefijo común ≥ 3 y ≥ 60 % de la palabra corta."""
    a, b = norm(a), norm(b)
    if not a or not b:
        return False
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n >= 3 and n >= 0.6 * min(len(a), len(b))


NAME_STOP = {"contra", "sobre", "entre", "para", "por", "del", "las", "los", "con", "segun", "jira"}


def prefix_score(a: str, b: str) -> float:
    a, b = norm(a), norm(b)
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    if n < 3 or n < 0.6 * min(len(a), len(b)):
        return 0.0
    return n / max(len(a), len(b))


def name_score(status: str, step_name: str) -> float:
    words = [w for w in norm(step_name).split() if len(w) >= 3 and w not in NAME_STOP]
    return max((prefix_score(status, w) for w in words), default=0.0)


def name_match(status: str, step_name: str) -> bool:
    return name_score(status, step_name) > 0


def file_stem(title: str) -> str:
    base = (title or "").rsplit(".", 1)[0]
    base = re.sub(r"[_\-]+", " ", base)
    base = re.sub(r"\b\d+\b", " ", base)
    base = re.sub(r"\s+", " ", base).strip()
    return base[:60] or "fichero"


def key_name(key: str) -> str:
    return key.split(":", 1)[0] if ":" in key else key


def key_value(key: str) -> str:
    return key.split(":", 1)[1] if ":" in key else key


# ─────────────────────────── carga ───────────────────────────


def _system_for(art: DiscoveryArtifact, source_kind: str, parent_kind: Optional[str]) -> str:
    if source_kind in ("m365_mail", "gmail"):
        return "correo"
    if source_kind in ("sharepoint", "onedrive"):
        return "sharepoint"
    if source_kind == "jira":
        return "jira"
    if source_kind == "fs":
        return "ficheros"
    # demo / mixto: por tipo de artefacto
    if art.kind in ("issue", "comentario") or (art.external_id or "").startswith("jira:"):
        return "jira"
    if art.kind == "email" or parent_kind == "email":
        return "correo"
    if art.url and "sharepoint" in art.url:
        return "sharepoint"
    return "ficheros"


def load(db: Session, campaign: DiscoveryCampaign) -> tuple[dict[str, Art], dict[str, ActorInfo]]:
    from app.models.org import OrgPosition

    src_kind = {s.id: s.kind for s in db.query(DiscoverySource).filter(DiscoverySource.campaign_id == campaign.id)}
    rows = db.query(DiscoveryArtifact).filter(DiscoveryArtifact.campaign_id == campaign.id).all()
    kinds = {a.id: a.kind for a in rows}
    arts: dict[str, Art] = {}
    for a in rows:
        if a.clase == "ruido":
            continue
        arts[a.id] = Art(id=a.id, kind=a.kind, title=a.title or "", clase=a.clase, keys=list(a.keys or []),
                         parent_id=a.parent_id, thread_key=a.thread_key,
                         system=_system_for(a, src_kind.get(a.source_id, ""), kinds.get(a.parent_id)), url=a.url)
    for e in (db.query(DiscoveryEvent).filter(DiscoveryEvent.campaign_id == campaign.id).order_by(DiscoveryEvent.ts)):
        art = arts.get(e.artifact_id)
        if art is not None:
            art.events.append(Ev(id=e.id, ts=e.ts, artifact_id=e.artifact_id, action=e.action, actor_id=e.actor_id,
                                 recipients=list(e.recipients or []), meta=dict(e.meta or {})))
    codes = {p.id: p.code for p in db.query(OrgPosition).all()}
    actors = {}
    for a in db.query(DiscoveryActor).all():
        code = codes.get(a.position_id) if a.position_id else None
        actors[a.id] = ActorInfo(id=a.id, kind=a.kind, position_id=a.position_id, unit_id=a.unit_id,
                                 pos_code=code or ("EXT" if a.kind == "externo" else "SIS" if a.kind == "sistema" else "INT"))
    return arts, actors


# ─────────────────────────── 1. casos ───────────────────────────


def build_cases(arts: dict[str, Art], window_days: int = 45) -> list[CaseData]:
    hubs = {a.id for a in arts.values() if a.clase == "produccion" and len(a.events) > HUB_MIN_EVENTS}
    uf = UF()
    key_count = Counter(k for a in arts.values() for k in set(a.keys))
    by_key: dict[str, str] = {}
    by_thread: dict[str, str] = {}
    for a in arts.values():
        if a.id in hubs:
            continue
        uf.find(a.id)
        if a.parent_id and a.parent_id in arts and a.parent_id not in hubs:
            uf.union(a.id, a.parent_id)
        if a.thread_key and a.kind == "email":
            if a.thread_key in by_thread:
                uf.union(a.id, by_thread[a.thread_key])
            else:
                by_thread[a.thread_key] = a.id
        for k in a.keys:
            if key_count[k] > 300:  # clave demasiado genérica: no une
                continue
            if k in by_key:
                uf.union(a.id, by_key[k])
            else:
                by_key[k] = a.id
    return _components(arts, uf, hubs, window_days)


def link_union(uf: UF, links: Iterable[tuple[str, str]], arts: dict[str, Art], hubs: set[str]) -> None:
    for a, b in links:
        if a in arts and b in arts and a not in hubs and b not in hubs:
            uf.union(a, b)


def _components(arts: dict[str, Art], uf: UF, hubs: set[str], window_days: int) -> list[CaseData]:
    groups: dict[str, list[str]] = defaultdict(list)
    for aid in arts:
        if aid not in hubs:
            groups[uf.find(aid)].append(aid)
    cases: list[CaseData] = []
    gap = timedelta(days=window_days)
    for members in groups.values():
        evs = sorted((e for m in members for e in arts[m].events if arts[m].kind != "adjunto"), key=lambda e: e.ts)
        if not evs:
            continue
        chunk: list[Ev] = [evs[0]]
        for e in evs[1:]:
            if e.ts - chunk[-1].ts > gap:
                cases.append(_case(chunk, arts))
                chunk = []
            chunk.append(e)
        cases.append(_case(chunk, arts))
    cases = [c for c in cases if len(c.events) >= 2]
    _anchor_hubs(arts, hubs, cases)
    return cases


def _case(events: list[Ev], arts: dict[str, Art]) -> CaseData:
    art_ids = {e.artifact_id for e in events}
    for aid in list(art_ids):
        p = arts[aid].parent_id
        if p:
            art_ids.add(p)
    for a in arts.values():  # adjuntos de los artefactos del caso
        if a.parent_id in art_ids:
            art_ids.add(a.id)
    keys = Counter(k for aid in art_ids if aid in arts for k in arts[aid].keys)
    non_jira = [k for k, _ in keys.most_common() if key_name(k) != "jira"]
    key = non_jira[0] if non_jira else (keys.most_common(1)[0][0] if keys else "")
    if not key:
        first = arts[events[0].artifact_id]
        key = "hilo:" + " ".join(sorted(title_words(first.title)))[:60]
    return CaseData(key=key, events=list(events), arts=art_ids)


def _anchor_hubs(arts: dict[str, Art], hubs: set[str], cases: list[CaseData]) -> None:
    if not hubs or not cases:
        return
    by_actor: dict[str, list[tuple[datetime, int]]] = defaultdict(list)
    by_recipient: dict[str, list[tuple[datetime, int]]] = defaultdict(list)
    for i, c in enumerate(cases):
        for e in c.events:
            if e.actor_id:
                by_actor[e.actor_id].append((e.ts, i))
            for r in e.recipients or []:
                by_recipient[r].append((e.ts, i))
    for hid in hubs:
        for e in arts[hid].events:
            best, best_d = None, ANCHOR_WINDOW
            # 1) la misma persona trabajó en un caso en ±60 min
            for ts, i in by_actor.get(e.actor_id or "", []):
                d = abs(ts - e.ts)
                if d <= best_d:
                    best, best_d = i, d
            # 2) o acababa de recibir un mensaje del caso (hasta 3 h antes)
            if best is None:
                best_d = RECIPIENT_WINDOW
                for ts, i in by_recipient.get(e.actor_id or "", []):
                    d = e.ts - ts
                    if timedelta(0) <= d <= best_d:
                        best, best_d = i, d
            if best is not None:
                e.anchored = True
                cases[best].events.append(e)
                cases[best].arts.add(hid)
    for c in cases:
        c.events.sort(key=lambda e: e.ts)


# ─────────────────────────── 2. proceso ───────────────────────────


@dataclass
class ProcInfo:
    id: str
    code: str
    name: str
    text_stems: set[str]
    lane_positions: dict[str, str]          # lane_key → position_id
    official_systems: set[str]
    steps: list[Any]                        # OrgProcessStep ordenados
    approver_positions: set[str]


def load_processes(db: Session) -> list[ProcInfo]:
    from app.models.org import OrgProcess

    out = []
    for p in db.query(OrgProcess).filter(OrgProcess.status != "descubierto").all():
        if not p.steps:
            continue
        lanes = {ln.get("key"): ln for ln in (p.lanes or []) if isinstance(ln, dict)}
        lane_pos = {k: ln.get("position_id") for k, ln in lanes.items() if ln.get("position_id")}
        systems = set()
        for ln in lanes.values():
            if ln.get("kind") == "sistema":
                for w in norm(ln.get("name")).split():
                    if w in SYSTEM_ALIASES:
                        systems.add(SYSTEM_ALIASES[w])
        for s in p.steps:
            for t in s.tools or []:
                if norm(str(t)) in SYSTEM_ALIASES:
                    systems.add(SYSTEM_ALIASES[norm(str(t))])
        approvers = {lane_pos[s.lane_key] for s in p.steps if s.kind in ("aprobacion", "decision") and s.lane_key in lane_pos}
        out.append(ProcInfo(id=p.id, code=p.code, name=p.name,
                            text_stems=stems(f"{p.name} {p.description or ''} {p.trigger or ''}"),
                            lane_positions=lane_pos, official_systems=systems,
                            steps=sorted(p.steps, key=lambda s: s.position), approver_positions=approvers))
    return out


def _case_words(case: CaseData, arts: dict[str, Art]) -> Counter:
    words: Counter = Counter()
    for aid in case.arts:
        if aid in arts:
            for w in title_words(arts[aid].title):
                words[w] += 1
    for k in {k for aid in case.arts if aid in arts for k in arts[aid].keys}:
        words.update(stems(key_name(k).replace("_", " ")))
    return words


def assign_process(case: CaseData, arts: dict[str, Art], actors: dict[str, ActorInfo],
                   procs: list[ProcInfo]) -> None:
    positions = {actors[e.actor_id].position_id for e in case.events
                 if e.actor_id in actors and actors[e.actor_id].position_id}
    words = _case_words(case, arts)
    top = {w for w, _ in words.most_common(6)}
    statuses = {e.meta.get("a") for e in case.events if e.action == "transiciona" and e.meta.get("a")}
    best, best_score = None, 0.0
    for p in procs:
        lane = set(p.lane_positions.values())
        pos_score = len(positions & lane) / max(1, len(positions)) if positions else 0.0
        name_score = len(top & p.text_stems) / max(1, min(len(top), len(p.text_stems))) if top else 0.0
        st_score = (sum(1 for s in statuses if any(name_match(s, st.name) for st in p.steps)) / len(statuses)
                    if statuses else 0.0)
        score = 0.45 * pos_score + 0.35 * min(1.0, name_score) + 0.2 * st_score
        if score > best_score:
            best, best_score = p, score
    if best is not None and best_score >= 0.35:
        case.process_id, case.score = best.id, round(best_score, 3)
        return
    kn = [key_name(k) for k in case.key.split(",") if not k.startswith("hilo:")]
    if kn and kn[0] != "jira":
        case.cluster = kn[0].replace("_", " ")
    else:
        common = [w for w, _ in words.most_common(3)]
        case.cluster = " ".join(common) or "sin clasificar"


# ─────────────────────────── 3. actividades ───────────────────────────


@dataclass
class ActDef:
    key: str
    name: str
    system: str
    step_key: Optional[str] = None
    official: bool = False
    process_id: Optional[str] = None
    words: Counter = field(default_factory=Counter)


def _doc_type(case: CaseData) -> str:
    kn = key_name(case.key)
    if kn and kn not in ("jira", "hilo"):
        return kn.replace("_", " ")
    return "documento"


def activity_for(e: Ev, art: Art, case: CaseData, actors: dict[str, ActorInfo], deliv_parents: set[str],
                 proc: Optional[ProcInfo]) -> tuple[str, str]:
    """(nombre, clave interna) de la actividad de un evento."""
    actor = actors.get(e.actor_id or "")
    frm = actor.pos_code if actor else "?"
    tos = sorted({actors[r].pos_code for r in e.recipients if r in actors})
    to = "+".join(tos[:2]) or "?"
    doc = _doc_type(case)
    if art.system == "jira":
        name = {"crea": "Alta en Jira", "comenta": "Comentario en Jira", "asigna": "Asignación en Jira"}.get(
            e.action, f"Jira: {e.meta.get('a') or e.action}")
        return name, name
    if art.kind == "email":
        has_doc = art.id in deliv_parents
        if frm == "EXT":
            name = f"Recepción de {doc} por correo" if has_doc else "Correo de externo"
            return name, name
        if "EXT" in tos:
            return f"Correo a externo ({frm})", f"correo>ext|{frm}"
        if proc is not None and actor is not None and actor.position_id in proc.approver_positions \
                and e.action == "responde":
            return f"Aprobación por correo ({frm})", f"aprob|{frm}"
        verb = {"reenvia": "Reenvío por correo", "responde": "Respuesta por correo"}.get(e.action, "Correo")
        return f"{verb} {frm}→{to}", f"{e.action}|{frm}|{to}"
    stem = file_stem(art.title)
    if e.action == "crea":
        verb = "Generación" if art.title.lower().endswith((".csv", ".dat", ".txt")) else "Alta"
    else:
        verb = "Actualización"
    return f"{verb} de {stem}", f"{verb}|{norm(stem)}"


def map_activity(act: ActDef, proc: Optional[ProcInfo], doc_word: set[str]) -> None:
    if proc is None:
        return
    act.official = act.system in proc.official_systems if proc.official_systems else True
    steps = [s for s in proc.steps if s.kind in WORK_KINDS]
    if act.name.startswith("Jira: "):
        status = act.name[6:]
        scored = sorted(((name_score(status, s.name), s) for s in steps), key=lambda x: -x[0])
        if scored and scored[0][0] > 0:
            act.step_key = scored[0][1].key
            return
    if act.name == f"Alta en {act.system.capitalize() if act.system != 'jira' else 'Jira'}" or act.name == "Alta en Jira":
        for s in steps:
            if act.system in {SYSTEM_ALIASES.get(norm(str(t)), "") for t in (s.tools or [])}:
                act.step_key = s.key
                return
    if act.name.startswith("Aprobación por correo"):
        for s in steps:
            if s.kind in ("aprobacion", "decision"):
                act.step_key = s.key
                return
    # Vocabulario: palabras de los títulos del grupo frente a nombre y descripción del paso
    top = {w for w, n in act.words.most_common(8) if n >= max(1, 0.4 * max(act.words.values() or [1]))}
    generic = {"corre", "respu", "reenv", "actua", "jira", "share", "excel", "fiche", "comen", "asign", "alta"}
    top = {w for w in top if w not in doc_word and w not in generic}
    if act.system not in ("correo",):
        top |= {w for w in stems(act.name) if w not in doc_word and w not in generic and len(w) >= 4}
    best, best_score = None, 0.0
    for s in steps:
        st = {w for w in stems(f"{s.name} {s.description or ''}") if w not in doc_word and w not in generic}
        if not st or not top:
            continue
        overlap = top & st
        score = len(overlap) / min(len(top), len(st))
        if overlap and score > best_score:
            best, best_score = s, score
    if best is not None and best_score >= 0.5:
        act.step_key = best.key


# ─────────────────────────── 4. ejecución completa ───────────────────────────


def mine_campaign(db: Session, campaign: DiscoveryCampaign) -> dict[str, Any]:
    from app.models.org import OrgProcess, OrgProcessStep

    scope = campaign.scope or {}
    window = int(scope.get("ventana_caso_dias", 45))
    arts, actors = load(db, campaign)
    hubs = {a.id for a in arts.values() if a.clase == "produccion" and len(a.events) > HUB_MIN_EVENTS}
    uf = UF()
    links = [(l.from_artifact_id, l.to_artifact_id) for l in
             db.query(DiscoveryLink).filter(DiscoveryLink.campaign_id == campaign.id)]
    # unión por claves, hilos y adjuntos + enlaces
    cases = _cases_with_links(arts, uf, hubs, links, window)
    procs = load_processes(db)
    by_proc = {p.id: p for p in procs}
    for c in cases:
        assign_process(c, arts, actors, procs)

    # Conservar nombres y pasos fijados por personas o agentes
    kept = {a.key: (a.name, a.step_key, a.named_by, a.process_id) for a in
            db.query(DiscoveryActivity).filter(DiscoveryActivity.campaign_id == campaign.id,
                                               DiscoveryActivity.named_by != "motor")}

    acts: dict[str, ActDef] = {}
    ev_act: dict[str, str] = {}
    deliv_parents = {a.parent_id for a in arts.values() if a.clase == "entregable" and a.parent_id}
    for c in cases:
        proc = by_proc.get(c.process_id or "")
        scope_key = proc.code if proc else f"grupo:{c.cluster}"
        for e in c.events:
            art = arts[e.artifact_id]
            name, k = activity_for(e, art, c, actors, deliv_parents, proc)
            key = f"{scope_key}|{art.system}|{k}"[:200]
            a = acts.get(key)
            if a is None:
                a = acts[key] = ActDef(key=key, name=name, system=art.system,
                                       process_id=proc.id if proc else None)
            a.words.update(title_words(art.title))
            ev_act[e.id] = key
    for c in cases:
        proc = by_proc.get(c.process_id or "")
        doc_word = stems(_doc_type(c))
        for e in c.events:
            a = acts[ev_act[e.id]]
            if a.step_key is None and a.process_id == (proc.id if proc else None) and not getattr(a, "_mapped", False):
                map_activity(a, proc, doc_word)
                a._mapped = True  # type: ignore[attr-defined]
    for key, (name, step_key, named_by, pid) in kept.items():
        if key in acts:
            acts[key].name = name
            acts[key].step_key = step_key

    # ── persistir (recalcula todo; los nombres fijados se conservan arriba)
    db.query(DiscoveryEvent).filter(DiscoveryEvent.campaign_id == campaign.id).update(
        {DiscoveryEvent.case_id: None, DiscoveryEvent.activity_id: None}, synchronize_session=False)
    db.query(DiscoveryCase).filter(DiscoveryCase.campaign_id == campaign.id).delete(synchronize_session=False)
    db.query(DiscoveryVariant).filter(DiscoveryVariant.campaign_id == campaign.id).delete(synchronize_session=False)
    db.query(DiscoveryActivity).filter(DiscoveryActivity.campaign_id == campaign.id).delete(synchronize_session=False)
    db.flush()

    act_rows: dict[str, DiscoveryActivity] = {}
    counts = Counter(ev_act.values())
    for key, a in acts.items():
        named_by = kept.get(key, (None, None, "motor"))[2]
        row = DiscoveryActivity(campaign_id=campaign.id, key=key, name=a.name[:200], system=a.system,
                                process_id=a.process_id, step_key=a.step_key, in_official_system=a.official,
                                named_by=named_by, n_events=counts[key])
        db.add(row)
        act_rows[key] = row
    db.flush()

    analysis: dict[str, Any] = {}
    groups: dict[str, list[CaseData]] = defaultdict(list)
    for c in cases:
        groups[c.process_id or f"grupo:{c.cluster}"].append(c)

    event_updates: list[dict[str, Any]] = []
    for gkey, gcases in groups.items():
        proc = by_proc.get(gkey)
        variants: dict[str, list[tuple[CaseData, list[str], int]]] = defaultdict(list)
        case_rows: list[tuple[DiscoveryCase, CaseData, list[str]]] = []
        for c in gcases:
            seq = _collapse([act_rows[ev_act[e.id]].name for e in c.events])
            lead = int((c.events[-1].ts - c.events[0].ts).total_seconds())
            units = sorted({actors[e.actor_id].unit_id for e in c.events
                            if e.actor_id in actors and actors[e.actor_id].unit_id})
            row = DiscoveryCase(campaign_id=campaign.id, key=key_value(c.key)[:200], process_id=c.process_id,
                                cluster=c.cluster, start_ts=c.events[0].ts, end_ts=c.events[-1].ts,
                                n_events=len(c.events), lead_time_s=lead, activities=seq, units=units)
            if proc is not None:
                row.conformance = conformance(c, proc, ev_act, acts)
            db.add(row)
            sig = hashlib.md5("|".join(seq).encode()).hexdigest()
            variants[sig].append((c, seq, lead))
            case_rows.append((row, c, seq))
        db.flush()
        var_rows = {}
        for sig, items in variants.items():
            leads = [x[2] for x in items]
            v = DiscoveryVariant(campaign_id=campaign.id, process_id=proc.id if proc else None,
                                 cluster=None if proc else gkey.split(":", 1)[1], signature=sig,
                                 activities=items[0][1], frequency=len(items),
                                 lead_time_p50=int(percentile(leads, 0.5) or 0),
                                 lead_time_p90=int(percentile(leads, 0.9) or 0))
            db.add(v)
            var_rows[sig] = v
        db.flush()
        for row, c, seq in case_rows:
            row.variant_id = var_rows[hashlib.md5("|".join(seq).encode()).hexdigest()].id
            for e in c.events:
                upd = {"id": e.id, "case_id": row.id, "activity_id": act_rows[ev_act[e.id]].id}
                if e.anchored:
                    upd["meta"] = {**(e.meta or {}), "anclado": True}
                event_updates.append(upd)
        analysis[gkey] = _group_analysis(gcases, case_rows, proc, ev_act, acts, actors, var_rows)
        if proc is not None:
            _write_step_metrics(db, proc, analysis[gkey], campaign)

    for i in range(0, len(event_updates), 1000):
        db.bulk_update_mappings(DiscoveryEvent, event_updates[i:i + 1000])
    db.flush()

    stats = dict(campaign.stats or {})
    stats["analisis"] = analysis
    stats["casos"] = len(cases)
    stats["actividades"] = len(acts)
    stats["minado_en"] = datetime.utcnow().isoformat(timespec="seconds")
    campaign.stats = stats
    campaign.last_analysis_at = datetime.utcnow()
    db.flush()
    return {"casos": len(cases), "grupos": len(groups), "actividades": len(acts)}


def _cases_with_links(arts: dict[str, Art], uf: UF, hubs: set[str], links: list[tuple[str, str]],
                      window: int) -> list[CaseData]:
    link_union(uf, links, arts, hubs)
    key_count = Counter(k for a in arts.values() for k in set(a.keys))
    by_key: dict[str, str] = {}
    by_thread: dict[str, str] = {}
    for a in arts.values():
        if a.id in hubs:
            continue
        uf.find(a.id)
        if a.parent_id and a.parent_id in arts and a.parent_id not in hubs:
            uf.union(a.id, a.parent_id)
        if a.thread_key and a.kind == "email":
            if a.thread_key in by_thread:
                uf.union(a.id, by_thread[a.thread_key])
            else:
                by_thread[a.thread_key] = a.id
        for k in a.keys:
            if key_count[k] > 300:
                continue
            if k in by_key:
                uf.union(a.id, by_key[k])
            else:
                by_key[k] = a.id
    return _components(arts, uf, hubs, window)


def _collapse(seq: list[str]) -> list[str]:
    out: list[str] = []
    for s in seq:
        if not out or out[-1] != s:
            out.append(s)
    return out


# ─────────────────────────── conformidad ───────────────────────────


def official_steps(proc: ProcInfo) -> list[Any]:
    return [s for s in proc.steps if s.kind in WORK_KINDS]


def conformance(case: CaseData, proc: ProcInfo, ev_act: dict[str, str], acts: dict[str, ActDef]) -> dict[str, Any]:
    official = official_steps(proc)
    order = {s.key: i for i, s in enumerate(official)}
    first: dict[str, datetime] = {}
    via_official: dict[str, bool] = defaultdict(bool)
    episodes: Counter = Counter()
    last_step = None
    extra = 0
    first_official_ts = None
    for e in case.events:
        a = acts[ev_act[e.id]]
        if a.official and first_official_ts is None:
            first_official_ts = e.ts
        if a.step_key and a.step_key in order:
            if a.step_key not in first:
                first[a.step_key] = e.ts
                # El paso cuenta como hecho en el sistema oficial solo si su primera huella está allí
                # (un «OK» por correo seguido de la transición en Jira es trabajo fuera del sistema).
                via_official[a.step_key] = a.official
            ep = (a.step_key, a.official)
            if ep != last_step:
                episodes[ep] += 1
            last_step = ep
        elif not e.anchored:
            extra += 1
    observed = sorted(first, key=lambda k: first[k])
    inversions = sum(1 for i in range(len(observed)) for j in range(i + 1, len(observed))
                     if order[observed[i]] > order[observed[j]])
    pairs = max(1, len(observed) * (len(observed) - 1) // 2)
    missing = [s.key for s in official if s.key not in first]
    fitness = (len(observed) / max(1, len(official))) * (1 - 0.5 * inversions / pairs)
    return {
        "fitness": round(fitness, 3),
        "observados": observed,
        "omitidos": missing,
        "fuera_de_sistema": [k for k in observed if not via_official[k]],
        "retrabajo": sorted({k for (k, _), n in episodes.items() if n > 1}),
        "extra": extra,
        "inversiones": inversions,
        "primer_evento_oficial_s": int((first_official_ts - case.events[0].ts).total_seconds())
        if first_official_ts else None,
        "pasos_ts": {k: v.isoformat() for k, v in first.items()},
    }


# ─────────────────────────── métricas ───────────────────────────


def _group_analysis(cases: list[CaseData], case_rows, proc: Optional[ProcInfo], ev_act: dict[str, str],
                    acts: dict[str, ActDef], actors: dict[str, ActorInfo], var_rows) -> dict[str, Any]:
    leads = [int((c.events[-1].ts - c.events[0].ts).total_seconds()) for c in cases]
    start = min(c.events[0].ts for c in cases)
    end = max(c.events[-1].ts for c in cases)
    months = max(1.0, (end - start).days / 30.0)

    # Transiciones entre actividades (grafo directo)
    trans: dict[tuple[str, str], list[float]] = defaultdict(list)
    trans_slot: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for c in cases:
        prev = None
        for e in c.events:
            name = acts[ev_act[e.id]].name
            if prev is not None and prev[0] != name:
                trans[(prev[0], name)].append((e.ts - prev[1]).total_seconds())
                trans_slot[(prev[0], name)][(e.ts.weekday(), e.ts.hour)] += 1
            prev = (name, e.ts)
    days = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

    def _slot(key) -> dict[str, Any]:
        slots = trans_slot[key]
        (wd, hr), n = slots.most_common(1)[0]
        share = n / max(1, sum(slots.values()))
        return {"calendario_pct": round(share, 2), "calendario": f"{days[wd]} {hr:02d}:00" if share >= 0.6 else None}

    transitions = sorted(
        ({"de": a, "a": b, "n": len(v), "espera_p50_s": int(percentile(v, 0.5) or 0),
          "espera_p90_s": int(percentile(v, 0.9) or 0), **_slot((a, b))} for (a, b), v in trans.items()),
        key=lambda t: -t["n"])[:60]

    # Traspasos entre unidades y colas por puesto
    handoffs = []
    queue: dict[str, list[float]] = defaultdict(list)
    queue_actors: dict[str, set[str]] = defaultdict(set)
    for c in cases:
        units = [actors[e.actor_id].unit_id for e in c.events if e.actor_id in actors
                 and actors[e.actor_id].kind == "interno" and actors[e.actor_id].unit_id and not e.anchored]
        handoffs.append(sum(1 for i in range(1, len(units)) if units[i] != units[i - 1]))
        for i in range(1, len(c.events)):
            e, p = c.events[i], c.events[i - 1]
            ac = actors.get(e.actor_id or "")
            if ac is None or ac.kind != "interno" or e.anchored:
                continue
            if e.actor_id in p.recipients or (ac.position_id and any(
                    actors.get(r) and actors[r].position_id == ac.position_id for r in p.recipients)):
                k = ac.position_id or ac.unit_id or "?"
                queue[k].append((e.ts - p.ts).total_seconds())
                queue_actors[k].add(e.actor_id)
    min_actors = int(settings.SPIDER_MIN_ACTORS)
    colas = []
    for k, vals in queue.items():
        colas.append({"puesto_id": k, "n": len(vals), "actores": len(queue_actors[k]),
                      "espera_p50_s": int(percentile(vals, 0.5) or 0),
                      "visible": len(queue_actors[k]) >= min_actors})

    out: dict[str, Any] = {
        "proceso_id": proc.id if proc else None,
        "proceso": proc.name if proc else None,
        "codigo": proc.code if proc else None,
        "grupo": None if proc else cases[0].cluster,
        "casos": len(cases),
        "casos_mes": round(len(cases) / months, 1),
        "variantes": len(var_rows),
        "variante_principal_pct": round(max(v.frequency for v in var_rows.values()) / len(cases), 3) if var_rows else 0,
        "lead_time_p50_s": int(percentile(leads, 0.5) or 0),
        "lead_time_p90_s": int(percentile(leads, 0.9) or 0),
        "traspasos_medios": round(sum(handoffs) / len(handoffs), 2) if handoffs else 0,
        "transiciones": transitions,
        "colas": sorted(colas, key=lambda c: -c["espera_p50_s"]),
        "desde": start.isoformat(),
        "hasta": end.isoformat(),
        "sistemas_oficiales": sorted(proc.official_systems) if proc else [],
    }
    # Herramientas paralelas: artefactos de producción tocados en muchos casos
    hub_cases: Counter = Counter()
    for c in cases:
        for e in {acts[ev_act[x.id]].name for x in c.events if x.anchored}:
            hub_cases[e] += 1
    out["herramientas_paralelas"] = [{"actividad": k, "casos": v, "pct": round(v / len(cases), 3)}
                                     for k, v in hub_cases.most_common(5)]
    if proc is None:
        return out

    conf = [row.conformance for row, _, _ in case_rows]
    official = official_steps(proc)
    steps_out = []
    for idx, s in enumerate(official):
        observed = [cf for cf in conf if s.key in cf["pasos_ts"]]
        waits, durs = [], []
        for cf, (row, c, _) in zip(conf, case_rows):
            ts = cf["pasos_ts"].get(s.key)
            if not ts:
                continue
            t = datetime.fromisoformat(ts)
            prev_ts = [datetime.fromisoformat(cf["pasos_ts"][o.key]) for o in official[:idx] if o.key in cf["pasos_ts"]]
            prev_ts = [p for p in prev_ts if p <= t]
            waits.append(max(0.0, (t - (max(prev_ts) if prev_ts else c.events[0].ts)).total_seconds()))
            nxt = [datetime.fromisoformat(cf["pasos_ts"][o.key]) for o in official[idx + 1:] if o.key in cf["pasos_ts"]]
            if nxt:
                durs.append((min(nxt) - t).total_seconds())
        n_obs = len(observed)
        steps_out.append({
            "key": s.key, "nombre": s.name, "tipo": s.kind,
            "observado_pct": round(n_obs / len(conf), 3) if conf else 0,
            "omitido_pct": round(1 - n_obs / len(conf), 3) if conf else 0,
            "fuera_de_sistema_pct": round(sum(1 for cf in observed if s.key in cf["fuera_de_sistema"]) / n_obs, 3)
            if n_obs else 0,
            "retrabajo_pct": round(sum(1 for cf in observed if s.key in cf["retrabajo"]) / n_obs, 3) if n_obs else 0,
            "espera_p50_s": int(percentile(waits, 0.5) or 0),
            "espera_p90_s": int(percentile(waits, 0.9) or 0),
            "duracion_p50_s": int(percentile(durs, 0.5) or 0) if durs else None,
            "casos_mes": round(n_obs / months, 1),
        })
    lags = [cf["primer_evento_oficial_s"] for cf in conf if cf.get("primer_evento_oficial_s") is not None]
    out.update({
        "fitness_media": round(sum(cf["fitness"] for cf in conf) / len(conf), 3) if conf else None,
        "pasos": steps_out,
        "registro_oficial_p50_s": int(percentile(lags, 0.5) or 0) if lags else None,
        "registro_oficial_p90_s": int(percentile(lags, 0.9) or 0) if lags else None,
        "sin_sistema_oficial_pct": round(sum(1 for cf in conf if cf.get("primer_evento_oficial_s") is None) / len(conf), 3)
        if conf else 0,
        "retrabajo_casos_pct": round(sum(1 for cf in conf if cf["retrabajo"]) / len(conf), 3) if conf else 0,
        "actividades_sin_paso": sorted({a.name for a in acts.values() if a.process_id == proc.id and not a.step_key}),
    })
    return out


def _write_step_metrics(db: Session, proc: ProcInfo, analysis: dict[str, Any], campaign: DiscoveryCampaign) -> None:
    from app.models.org import OrgProcessStep

    by_key = {s["key"]: s for s in analysis.get("pasos", [])}
    for step in db.query(OrgProcessStep).filter(OrgProcessStep.process_id == proc.id):
        m = by_key.get(step.key)
        if not m:
            continue
        step.medido = {
            "freq_mes": m["casos_mes"],
            "espera_p50_h": round(m["espera_p50_s"] / 3600, 1),
            "duracion_p50_h": round(m["duracion_p50_s"] / 3600, 1) if m["duracion_p50_s"] is not None else None,
            "fuera_de_sistema_pct": m["fuera_de_sistema_pct"],
            "omitido_pct": m["omitido_pct"],
            "retrabajo_pct": m["retrabajo_pct"],
            "medido_en": datetime.utcnow().isoformat(timespec="seconds"),
            "campana": campaign.id,
        }


# ─────────────────────────── exportación XES ───────────────────────────


def export_xes(db: Session, campaign: DiscoveryCampaign, process_id: Optional[str] = None) -> str:
    """Log de eventos en XES (IEEE 1849) para herramientas externas de minería. Solo seudónimos."""
    q = db.query(DiscoveryCase).filter(DiscoveryCase.campaign_id == campaign.id)
    if process_id:
        q = q.filter(DiscoveryCase.process_id == process_id)
    acts = {a.id: a for a in db.query(DiscoveryActivity).filter(DiscoveryActivity.campaign_id == campaign.id)}
    actors = {a.id: a.pseudonym for a in db.query(DiscoveryActor).all()}
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<log xes.version="1.0" xmlns="http://www.xes-standard.org/">',
             '<extension name="Concept" prefix="concept" uri="http://www.xes-standard.org/concept.xesext"/>',
             '<extension name="Time" prefix="time" uri="http://www.xes-standard.org/time.xesext"/>',
             '<extension name="Organizational" prefix="org" uri="http://www.xes-standard.org/org.xesext"/>']
    for c in q.order_by(DiscoveryCase.start_ts):
        lines.append(f'<trace><string key="concept:name" value="{escape(c.key, {chr(34): "&quot;"})}"/>')
        for e in (db.query(DiscoveryEvent).filter(DiscoveryEvent.case_id == c.id).order_by(DiscoveryEvent.ts)):
            act = acts.get(e.activity_id)
            name = escape(act.name if act else e.action, {'"': "&quot;"})
            lines.append(
                f'<event><string key="concept:name" value="{name}"/>'
                f'<date key="time:timestamp" value="{e.ts.isoformat()}Z"/>'
                f'<string key="org:resource" value="{actors.get(e.actor_id, "—")}"/>'
                f'<string key="cwp:sistema" value="{act.system if act else ""}"/></event>')
        lines.append("</trace>")
    lines.append("</log>")
    return "\n".join(lines)
