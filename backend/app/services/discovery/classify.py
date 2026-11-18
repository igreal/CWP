"""Clasificación de artefactos en tres escalones: reglas → modelo → LLM.

Clases: ``entregable`` (persiste, se versiona y se consume aguas abajo), ``coordinacion`` (efímera,
mueve el trabajo), ``produccion`` (artefacto de trabajo vivo: Excel de control, lotes), ``estado``
(registro en un sistema de gestión: incidencias Jira) y ``ruido`` (envíos automáticos, boletines).

La etiqueta humana manda siempre (``clase``), pero se guarda lo que decía el clasificador
(``clase_auto``) para medir su precisión. La puerta de calidad impide calcular hallazgos con un
clasificador que no alcanza el umbral.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import re
import time
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Optional

import yaml
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logger import get_logger
from app.models.discovery import (
    CLASSES,
    DiscoveryArtifact,
    DiscoveryCampaign,
    DiscoveryEvent,
    DiscoveryLabel,
    DiscoveryLink,
)
from app.services.discovery.common import norm, redact

logger = get_logger(__name__)

DEFAULT_RULES_YAML = """\
# Escalón 1 · reglas de clasificación (se evalúan en orden; gana la primera que encaja).
# Condiciones: igualdad, lista de valores, o comparación como texto (">=3", "<2").
- nombre: ruido
  si: {ruido: true}
  clase: ruido
  confianza: 0.99
  motivo: Envío automático, notificación o lista de distribución
- nombre: incidencia
  si: {tipo: issue}
  clase: estado
  confianza: 0.95
  motivo: Registro de estado en un sistema de gestión
- nombre: comentario-sistema
  si: {tipo: comentario}
  clase: coordinacion
  confianza: 0.9
  motivo: Comentario de seguimiento sobre un registro
- nombre: lote-generado
  si: {tipo: fichero, extension: [csv, dat, txt], ubicacion: [proyecto, sistema]}
  clase: produccion
  confianza: 0.9
  motivo: Lote generado para otro sistema
- nombre: documento-vivo
  si: {tipo: fichero, versiones: ">=10", editores: ">=2"}
  clase: produccion
  confianza: 0.9
  motivo: Documento vivo con muchas versiones y editores, sin estado final
- nombre: consumido-aguas-abajo
  si: {tipo: [adjunto, fichero], extension: [pdf, docx, pptx, xlsx], aguas_abajo: ">=1", versiones: "<=3"}
  clase: entregable
  confianza: 0.93
  motivo: Se consume aguas abajo (mismo documento en otro sistema o referenciado)
- nombre: intercambio-externo
  si: {tipo: adjunto, extension: [pdf, docx, xlsx, zip], externo: true}
  clase: entregable
  confianza: 0.9
  motivo: Documento intercambiado con un externo
- nombre: documento-cerrado
  si: {tipo: [adjunto, fichero], extension: [pdf, docx, pptx], versiones: "<=3"}
  clase: entregable
  confianza: 0.8
  motivo: Documento cerrado con pocas versiones
- nombre: respuesta-o-reenvio
  si: {tipo: email, accion: [responde, reenvia]}
  clase: coordinacion
  confianza: 0.92
  motivo: Respuesta o reenvío dentro de un hilo
- nombre: correo-con-adjunto
  si: {tipo: email, adjuntos: ">=1"}
  clase: coordinacion
  confianza: 0.85
  motivo: Mensaje que transporta un entregable
- nombre: correo
  si: {tipo: email}
  clase: coordinacion
  confianza: 0.8
  motivo: Mensaje sin documento propio
- nombre: hoja-con-versiones
  si: {tipo: fichero, extension: [xlsx, xls, ods], versiones: ">=3"}
  clase: produccion
  confianza: 0.75
  motivo: Hoja de cálculo que se edita repetidamente
"""

RULE_KEEP = 0.9     # por encima, no se consulta al modelo
MODEL_KEEP = 0.8    # por encima, no se consulta al LLM
QUEUE_BELOW = 0.6   # por debajo, a la cola de etiquetado


# ─────────────────────────── señales ───────────────────────────


def _ext(title: Optional[str]) -> str:
    if not title or "." not in title:
        return ""
    return title.rsplit(".", 1)[-1].lower()[:6]


def compute_features(db: Session, campaign: DiscoveryCampaign, arts: list[DiscoveryArtifact]) -> None:
    """Rellena ``artifact.features`` con agregados de eventos y enlaces (una pasada por lote)."""
    if not arts:
        return
    ids = [a.id for a in arts]
    first_action: dict[str, str] = {}
    n_events: Counter = Counter()
    for aid, action, ts in (db.query(DiscoveryEvent.artifact_id, DiscoveryEvent.action, DiscoveryEvent.ts)
                            .filter(DiscoveryEvent.artifact_id.in_(ids)).order_by(DiscoveryEvent.ts)):
        n_events[aid] += 1
        first_action.setdefault(aid, action)
    children = Counter(dict(db.query(DiscoveryArtifact.parent_id, func.count(DiscoveryArtifact.id))
                            .filter(DiscoveryArtifact.parent_id.in_(ids)).group_by(DiscoveryArtifact.parent_id).all()))
    downstream: Counter = Counter()
    for frm, to, kind in (db.query(DiscoveryLink.from_artifact_id, DiscoveryLink.to_artifact_id, DiscoveryLink.kind)
                          .filter(DiscoveryLink.campaign_id == campaign.id,
                                  DiscoveryLink.kind.in_(["mismo_hash", "referencia_url"]))
                          .filter((DiscoveryLink.from_artifact_id.in_(ids)) | (DiscoveryLink.to_artifact_id.in_(ids)))):
        downstream[frm] += 1
        downstream[to] += 1
    parent_kind = dict(db.query(DiscoveryArtifact.id, DiscoveryArtifact.kind)
                       .filter(DiscoveryArtifact.id.in_([a.parent_id for a in arts if a.parent_id])).all())
    threads = Counter(dict(db.query(DiscoveryArtifact.thread_key, func.count(DiscoveryArtifact.id))
                           .filter(DiscoveryArtifact.campaign_id == campaign.id, DiscoveryArtifact.kind == "email",
                                   DiscoveryArtifact.thread_key.in_([a.thread_key for a in arts if a.thread_key]))
                           .group_by(DiscoveryArtifact.thread_key).all()))
    for a in arts:
        span = 0.0
        if a.first_seen and a.last_modified:
            span = (a.last_modified - a.first_seen).total_seconds() / 86400
        down = downstream[a.id] + (1 if a.parent_id and parent_kind.get(a.parent_id) == "issue" else 0)
        a.features = {
            "tipo": a.kind,
            "extension": _ext(a.title),
            "ubicacion": a.location_kind or "",
            "versiones": int(a.version_count or 1),
            "editores": int(a.editor_count or 1),
            "externo": bool(a.external_audience),
            "eventos": int(n_events[a.id]),
            "accion": first_action.get(a.id, ""),
            "adjuntos": int(children[a.id]),
            "aguas_abajo": int(down),
            "hilo": int(threads.get(a.thread_key, 0)) if a.thread_key else 0,
            "vida_dias": round(span, 1),
            "ruido": bool((a.meta or {}).get("ruido")),
            "padre": parent_kind.get(a.parent_id, "") if a.parent_id else "",
        }


# ─────────────────────────── escalón 1: reglas ───────────────────────────


def load_rules(campaign: DiscoveryCampaign) -> list[dict[str, Any]]:
    text = (campaign.rules_yaml or "").strip() or DEFAULT_RULES_YAML
    rules = yaml.safe_load(text) or []
    if not isinstance(rules, list):
        raise ValueError("Las reglas deben ser una lista")
    for r in rules:
        if not isinstance(r, dict) or r.get("clase") not in CLASSES:
            raise ValueError(f"Regla no válida (clase desconocida): {r}")
    return rules


def validate_rules_yaml(text: str) -> list[dict[str, Any]]:
    try:
        rules = yaml.safe_load(text or "") or []
    except yaml.YAMLError as exc:
        raise ValueError(f"YAML no válido: {exc}") from exc
    if not isinstance(rules, list) or not rules:
        raise ValueError("Las reglas deben ser una lista no vacía")
    for r in rules:
        if not isinstance(r, dict) or r.get("clase") not in CLASSES or not isinstance(r.get("si"), dict):
            raise ValueError(f"Regla no válida: {r}")
        float(r.get("confianza", 0.8))
    return rules


_CMP = re.compile(r"^(>=|<=|>|<|==|!=)\s*(-?\d+(?:\.\d+)?)$")


def _match(value: Any, cond: Any) -> bool:
    if isinstance(cond, list):
        return value in cond
    if isinstance(cond, str):
        m = _CMP.match(cond.strip())
        if m:
            try:
                v, n = float(value), float(m.group(2))
            except (TypeError, ValueError):
                return False
            return {">=": v >= n, "<=": v <= n, ">": v > n, "<": v < n, "==": v == n, "!=": v != n}[m.group(1)]
        if cond.startswith("contiene:"):
            return cond.split(":", 1)[1].strip().lower() in str(value or "").lower()
    return value == cond


def apply_rules(rules: list[dict[str, Any]], features: dict[str, Any], title: str = "") -> Optional[tuple[str, float, str]]:
    feats = {**features, "titulo": title or ""}
    for r in rules:
        if all(_match(feats.get(k), c) for k, c in (r.get("si") or {}).items()):
            return r["clase"], float(r.get("confianza", 0.8)), str(r.get("motivo") or r.get("nombre") or "regla")
    return None


# ─────────────────────────── escalón 2: modelo ───────────────────────────

DIM = 512


def _tokens(features: dict[str, Any], title: Optional[str]) -> list[str]:
    toks = []
    for k in ("tipo", "extension", "ubicacion", "accion", "padre"):
        toks.append(f"{k}={features.get(k, '')}")
    for k in ("externo", "ruido"):
        toks.append(f"{k}={bool(features.get(k))}")
    for k, cuts in (("versiones", (2, 4, 10, 30)), ("editores", (2, 3, 5)), ("adjuntos", (1, 2)),
                    ("aguas_abajo", (1, 2)), ("hilo", (2, 4, 8)), ("vida_dias", (1, 7, 30))):
        v = float(features.get(k) or 0)
        toks.append(f"{k}>{sum(1 for c in cuts if v >= c)}")
    t = norm(re.sub(r"[A-Z]{1,5}-\d[\d-]*", " ", title or ""))
    toks.extend(f"w={w}" for w in t.split() if len(w) >= 3 and not w.isdigit())
    return toks


def _vec(tokens: list[str]) -> dict[int, float]:
    out: dict[int, float] = defaultdict(float)
    for tok in tokens:
        out[int(hashlib.md5(tok.encode()).hexdigest()[:8], 16) % DIM] += 1.0
    return out


def train_model(samples: list[tuple[list[str], str]], epochs: int = 40, lr: float = 0.3, seed: int = 3) -> dict[str, Any]:
    """Regresión logística multinomial (SGD) sobre tokens con hashing. Sin dependencias externas."""
    classes = sorted({c for _, c in samples})
    weights = {c: [0.0] * (DIM + 1) for c in classes}
    rng = random.Random(seed)
    data = [(_vec(t), c) for t, c in samples]
    for ep in range(epochs):
        rng.shuffle(data)
        rate = lr / (1 + 0.1 * ep)
        for x, y in data:
            probs = _softmax(weights, x)
            for c in classes:
                grad = probs[c] - (1.0 if c == y else 0.0)
                w = weights[c]
                w[DIM] -= rate * grad
                for i, v in x.items():
                    w[i] -= rate * (grad * v + 1e-4 * w[i])
    return {"version": 1, "clases": classes, "pesos": weights, "n": len(samples),
            "entrenado_en": datetime.utcnow().isoformat(timespec="seconds")}


def _softmax(weights: dict[str, list[float]], x: dict[int, float]) -> dict[str, float]:
    scores = {c: w[DIM] + sum(w[i] * v for i, v in x.items()) for c, w in weights.items()}
    m = max(scores.values())
    exps = {c: math.exp(s - m) for c, s in scores.items()}
    z = sum(exps.values())
    return {c: e / z for c, e in exps.items()}


def predict(model: dict[str, Any], tokens: list[str]) -> tuple[str, float]:
    probs = _softmax(model["pesos"], _vec(tokens))
    best = max(probs, key=probs.get)
    return best, probs[best]


def retrain(db: Session, campaign: DiscoveryCampaign) -> dict[str, Any]:
    min_labels = int((campaign.scope or {}).get("min_etiquetas_modelo", 20))
    rows = (db.query(DiscoveryLabel, DiscoveryArtifact)
            .join(DiscoveryArtifact, DiscoveryArtifact.id == DiscoveryLabel.artifact_id)
            .filter(DiscoveryLabel.campaign_id == campaign.id).all())
    samples = [(_tokens(a.features or {}, a.title), lab.clase) for lab, a in rows]
    if len(samples) < min_labels or len({c for _, c in samples}) < 2:
        return {"entrenado": False, "etiquetas": len(samples), "minimo": min_labels}
    model = train_model(samples)
    # Exactitud de entrenamiento (orientativa; la precisión real se mide con clase_auto vs etiqueta)
    ok = sum(1 for t, c in samples if predict(model, t)[0] == c)
    model["exactitud_entrenamiento"] = round(ok / len(samples), 3)
    campaign.classifier = model
    return {"entrenado": True, "etiquetas": len(samples), "exactitud_entrenamiento": model["exactitud_entrenamiento"]}


# ─────────────────────────── escalón 3: LLM ───────────────────────────

LLM_SYSTEM = (
    "Clasificas artefactos de trabajo de una empresa a partir de sus METADATOS (sin contenido). Clases:\n"
    "- entregable: resultado del trabajo que persiste, se versiona y otro lo consume (factura, informe, contrato).\n"
    "- coordinacion: mensaje o comentario efímero que mueve el trabajo (preguntas, avisos, OK, reenvíos).\n"
    "- produccion: artefacto de trabajo vivo o intermedio (hoja de control que se edita a diario, lote para otro sistema).\n"
    "- estado: registro en un sistema de gestión (ticket, incidencia).\n"
    "- ruido: envíos automáticos, boletines, notificaciones.\n"
    "Responde SOLO con un array JSON: [{\"id\": \"...\", \"clase\": \"...\", \"confianza\": 0.0-1.0, "
    "\"evidencias\": [\"...\"]}]."
)


def _llm_item(a: DiscoveryArtifact) -> dict[str, Any]:
    f = a.features or {}
    title = redact(re.sub(r"\b[A-Z]{1,8}-\d[\d-]*\b", "[clave]", a.title or ""), 120)
    return {"id": a.id, "tipo": f.get("tipo"), "extension": f.get("extension"), "ubicacion": f.get("ubicacion"),
            "versiones": f.get("versiones"), "editores": f.get("editores"), "externo": f.get("externo"),
            "accion": f.get("accion"), "adjuntos": f.get("adjuntos"), "aguas_abajo": f.get("aguas_abajo"),
            "mensajes_en_hilo": f.get("hilo"), "vida_dias": f.get("vida_dias"), "titulo": title}


def _parse_llm(text: str) -> list[dict[str, Any]]:
    text = (text or "").strip()
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    return [d for d in data if isinstance(d, dict) and d.get("clase") in CLASSES and d.get("id")]


def llm_budget_left(campaign: DiscoveryCampaign) -> int:
    budget = int((campaign.scope or {}).get("presupuesto_tokens", 300_000))
    return budget - int(campaign.tokens_used or 0)


def classify_with_llm(db: Session, campaign: DiscoveryCampaign, arts: list[DiscoveryArtifact]) -> int:
    if not arts or not settings.SPIDER_LLM_CLASSIFY:
        return 0
    from app.services.llm.foundry_client import chat_completion

    done = 0
    batch = max(1, int(settings.SPIDER_LLM_BATCH))
    for i in range(0, len(arts), batch):
        if llm_budget_left(campaign) <= 0:
            logger.info("Spider: presupuesto de tokens agotado", extra_data={"campaign": campaign.id})
            break
        chunk = arts[i:i + batch]
        payload = json.dumps([_llm_item(a) for a in chunk], ensure_ascii=False)
        t0 = time.monotonic()
        try:
            resp = chat_completion([{"role": "system", "content": LLM_SYSTEM},
                                    {"role": "user", "content": payload}], temperature=0, max_tokens=2500)
        except Exception as exc:  # noqa: BLE001 — sin LLM, se queda la decisión de las reglas
            logger.warning("Spider: clasificación LLM no disponible", extra_data={"error": str(exc)})
            break
        usage = getattr(resp, "usage", None)
        campaign.tokens_used = int(campaign.tokens_used or 0) + int(getattr(usage, "total_tokens", 0) or 0)
        _record_usage(db, resp, t0)
        content = resp.choices[0].message.content if resp.choices else ""
        by_id = {a.id: a for a in chunk}
        for d in _parse_llm(content):
            a = by_id.get(str(d["id"]))
            if a is None:
                continue
            conf = max(0.0, min(1.0, float(d.get("confianza") or 0.6)))
            a.clase_auto, a.clase_confianza, a.clase_metodo = d["clase"], conf, "llm"
            a.clase_evidencias = [str(e)[:200] for e in (d.get("evidencias") or [])][:4]
            done += 1
    return done


def _record_usage(db: Session, resp: Any, t0: float) -> None:
    try:
        from app.services.llm.llm_usage_service import record_llm_usage

        record_llm_usage(db, resp, surface="chat", latency_ms=int((time.monotonic() - t0) * 1000))
    except Exception:  # noqa: BLE001 — la contabilidad no frena la clasificación
        pass


# ─────────────────────────── orquestación ───────────────────────────


def classify_campaign(db: Session, campaign: DiscoveryCampaign, *, use_llm: bool = True,
                      only_unclassified: bool = False) -> dict[str, Any]:
    rules = load_rules(campaign)
    q = db.query(DiscoveryArtifact).filter(DiscoveryArtifact.campaign_id == campaign.id)
    if only_unclassified:
        q = q.filter(DiscoveryArtifact.clase_auto.is_(None))
    arts = q.all()
    for i in range(0, len(arts), 1000):
        compute_features(db, campaign, arts[i:i + 1000])
    model = campaign.classifier if (campaign.classifier or {}).get("pesos") else None
    labels = {lab.artifact_id: lab.clase for lab in
              db.query(DiscoveryLabel).filter(DiscoveryLabel.campaign_id == campaign.id)}
    by_method: Counter = Counter()
    for_llm: list[DiscoveryArtifact] = []
    for a in arts:
        res = apply_rules(rules, a.features or {}, a.title or "")
        clase, conf, motivo, method = (res[0], res[1], res[2], "reglas") if res else (None, 0.0, "", None)
        if model is not None and conf < RULE_KEEP:
            pc, pp = predict(model, _tokens(a.features or {}, a.title))
            if pp >= MODEL_KEEP or clase is None or pp > conf:
                clase, conf, motivo, method = pc, round(pp, 3), "Modelo entrenado con las etiquetas de la campaña", "modelo"
        a.clase_auto, a.clase_confianza, a.clase_metodo = clase, conf, method
        a.clase_evidencias = [motivo] if motivo else []
        if conf < MODEL_KEEP:
            for_llm.append(a)
    if use_llm and for_llm:
        classify_with_llm(db, campaign, for_llm)
    for a in arts:
        if a.id in labels:
            a.clase, a.clase_metodo = labels[a.id], "humano"
        else:
            a.clase = a.clase_auto
        by_method[a.clase_metodo or "sin_clase"] += 1
    db.flush()
    stats = dict(campaign.stats or {})
    stats["clasificacion"] = {"artefactos": len(arts), "por_metodo": dict(by_method),
                              "en": datetime.utcnow().isoformat(timespec="seconds")}
    campaign.stats = stats
    return stats["clasificacion"]


def label(db: Session, campaign: DiscoveryCampaign, artifact: DiscoveryArtifact, clase: str,
          user_id: Optional[str]) -> DiscoveryLabel:
    if clase not in CLASSES:
        raise ValueError(f"Clase desconocida: {clase}")
    lab = db.query(DiscoveryLabel).filter(DiscoveryLabel.artifact_id == artifact.id).first()
    if lab is None:
        lab = DiscoveryLabel(campaign_id=campaign.id, artifact_id=artifact.id, clase_auto=artifact.clase_auto)
        db.add(lab)
    lab.clase = clase
    lab.user_id = user_id
    artifact.clase, artifact.clase_metodo = clase, "humano"
    db.flush()
    return lab


def labeling_queue(db: Session, campaign: DiscoveryCampaign, limit: int = 30) -> list[DiscoveryArtifact]:
    """Primero lo más dudoso, con variedad de clases (aprendizaje activo)."""
    labeled = db.query(DiscoveryLabel.artifact_id).filter(DiscoveryLabel.campaign_id == campaign.id)
    cands = (db.query(DiscoveryArtifact)
             .filter(DiscoveryArtifact.campaign_id == campaign.id, ~DiscoveryArtifact.id.in_(labeled))
             .order_by(DiscoveryArtifact.clase_confianza.asc().nullsfirst(), DiscoveryArtifact.first_seen.desc())
             .limit(limit * 6).all())
    per_class: dict[str, list[DiscoveryArtifact]] = defaultdict(list)
    for a in cands:
        per_class[a.clase_auto or "?"].append(a)
    out: list[DiscoveryArtifact] = []
    while len(out) < limit and any(per_class.values()):
        for c in list(per_class):
            if per_class[c]:
                out.append(per_class[c].pop(0))
                if len(out) >= limit:
                    break
    return out


def quality(db: Session, campaign: DiscoveryCampaign) -> dict[str, Any]:
    """Precisión y cobertura por clase: lo que decía el clasificador frente a la etiqueta humana."""
    scope = campaign.scope or {}
    rows = db.query(DiscoveryLabel).filter(DiscoveryLabel.campaign_id == campaign.id).all()
    pred: Counter = Counter()
    true: Counter = Counter()
    hit: Counter = Counter()
    for r in rows:
        if r.clase_auto:
            pred[r.clase_auto] += 1
        true[r.clase] += 1
        if r.clase_auto == r.clase:
            hit[r.clase] += 1
    per_class = {}
    for c in CLASSES:
        per_class[c] = {
            "etiquetas": true[c],
            "predichas": pred[c],
            "precision": round(hit[c] / pred[c], 3) if pred[c] else None,
            "cobertura": round(hit[c] / true[c], 3) if true[c] else None,
        }
    min_labels = int(scope.get("min_etiquetas", 30))
    threshold = float(scope.get("umbral_precision", 0.85))
    gate_on = scope.get("puerta_calidad", True) is not False
    checked = [c for c in ("entregable", "coordinacion") if pred[c] >= 3]
    meets = len(rows) >= min_labels and all((per_class[c]["precision"] or 0) >= threshold for c in checked) \
        and len(checked) >= 1
    return {
        "etiquetas": len(rows),
        "minimo": min_labels,
        "umbral": threshold,
        "por_clase": per_class,
        "exactitud": round(sum(hit.values()) / len(rows), 3) if rows else None,
        "puerta_activa": gate_on,
        "supera_puerta": (not gate_on) or meets,
        "motivo": None if ((not gate_on) or meets) else (
            f"Faltan etiquetas ({len(rows)}/{min_labels})" if len(rows) < min_labels
            else f"Precisión por debajo de {threshold:.0%} en entregable o coordinación"),
    }
