"""Utilidades compartidas: seudonimización, redacción, claves de correlación y estadística."""
from __future__ import annotations

import hashlib
import hmac
import re
import statistics
import unicodedata
from datetime import datetime
from typing import Any, Iterable, Optional

from app.core.config import settings

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?34[\s.\-]?)?[6789]\d{2}[\s.\-]?\d{3}[\s.\-]?\d{3}(?!\d)")
NIF_RE = re.compile(r"\b(?:\d{8}[A-HJ-NP-TV-Z]|[XYZ]\d{7}[A-HJ-NP-TV-Z])\b", re.IGNORECASE)
IBAN_RE = re.compile(r"\bES\d{2}(?:[\s]?\d{4}){5}\b", re.IGNORECASE)

# Asunto marcado como privado: se excluye siempre, aunque la campaña no lo diga.
PRIVATE_SUBJECT_RE = re.compile(r"\b(privad[oa]|personal|confidencial|m[eé]dic[oa]|baja laboral|n[oó]mina)\b", re.I)

DEFAULT_KEYS = [
    {"nombre": "jira", "patron": r"\b[A-Z][A-Z0-9]{1,9}-\d{1,6}\b"},
]


def norm(text: str | None) -> str:
    """minúsculas sin tildes ni signos repetidos (para comparar nombres)."""
    if not text:
        return ""
    t = unicodedata.normalize("NFKD", text)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9ñ ]+", " ", t)).strip()


def stems(text: str | None, n: int = 5) -> set[str]:
    """Raíces de n letras de las palabras significativas: «Aprobación» ~ «Aprobada»."""
    stop = {"de", "del", "la", "el", "los", "las", "en", "por", "con", "para", "una", "uno", "y", "o", "a", "al",
            "contra", "sobre", "entre", "segun", "hasta", "desde", "mismo", "misma", "cada", "todo", "toda", "sus"}
    return {w[:n] for w in norm(text).split() if len(w) >= 3 and w not in stop}


def similarity(a: str | None, b: str | None) -> float:
    sa, sb = stems(a), stems(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


# ─────────────────────────── seudonimización ───────────────────────────


def _pseudo_key() -> bytes:
    raw = (getattr(settings, "CWP_SECRETS_KEY", "") or "").strip() or settings.JWT_SECRET
    return hashlib.sha256(("cwp-spider-actor:" + raw).encode()).digest()


def actor_hash(tenant_id: str, email: str) -> str:
    """HMAC por empresa: el mismo correo da hashes distintos en empresas distintas."""
    msg = f"{tenant_id}|{(email or '').strip().lower()}".encode()
    return hmac.new(_pseudo_key(), msg, hashlib.sha256).hexdigest()


def email_domain(email: str | None) -> Optional[str]:
    if not email or "@" not in email:
        return None
    return email.rsplit("@", 1)[1].strip().lower() or None


def redact(text: str | None, limit: int = 400) -> Optional[str]:
    """Quita correos, teléfonos, NIF e IBAN de títulos y asuntos."""
    if not text:
        return text
    t = EMAIL_RE.sub("[correo]", text)
    t = IBAN_RE.sub("[iban]", t)
    t = NIF_RE.sub("[nif]", t)
    t = PHONE_RE.sub("[tel]", t)
    return t[:limit]


# ─────────────────────────── claves de correlación ───────────────────────────


def compile_keys(scope: dict[str, Any] | None) -> list[tuple[str, re.Pattern[str]]]:
    specs = list((scope or {}).get("claves_correlacion") or [])
    names = {s.get("nombre") for s in specs}
    for d in DEFAULT_KEYS:
        if d["nombre"] not in names:
            specs.append(d)
    out: list[tuple[str, re.Pattern[str]]] = []
    for s in specs:
        try:
            out.append((str(s.get("nombre") or "clave"), re.compile(str(s.get("patron")))))
        except re.error:
            continue
    return out


def find_keys(patterns: list[tuple[str, re.Pattern[str]]], *texts: str | None) -> list[str]:
    """Claves «nombre:valor» encontradas en los textos (sin repetir, en orden)."""
    seen: list[str] = []
    for text in texts:
        if not text:
            continue
        for name, rx in patterns:
            for m in rx.finditer(text):
                val = f"{name}:{m.group(0).upper()}"
                if val not in seen:
                    seen.append(val)
    return seen


# ─────────────────────────── estadística ───────────────────────────


def percentile(values: Iterable[float], p: float) -> Optional[float]:
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return None
    if len(vals) == 1:
        return float(vals[0])
    k = (len(vals) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(vals) - 1)
    return float(vals[lo] + (vals[hi] - vals[lo]) * (k - lo))


def median(values: Iterable[float]) -> Optional[float]:
    vals = [v for v in values if v is not None]
    return float(statistics.median(vals)) if vals else None


def hours(seconds: float | None) -> Optional[float]:
    return None if seconds is None else round(seconds / 3600.0, 1)


def human_duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    s = int(seconds)
    if s < 3600:
        return f"{max(1, s // 60)} min"
    if s < 86400:
        return f"{s // 3600} h {(s % 3600) // 60:02d} min"
    return f"{s // 86400} d {(s % 86400) // 3600} h"


def parse_ts(value: Any) -> Optional[datetime]:
    """ISO 8601 (con Z u offset) → datetime UTC naive."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip().replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            m = re.match(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(\.\d+)?([+-]\d{2})(\d{2})$", text)
            if not m:
                return None
            dt = datetime.fromisoformat(f"{m.group(1)}{m.group(3)}:{m.group(4)}")
    if dt.tzinfo is not None:
        from datetime import timezone

        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def band(value: float, thresholds: list[float]) -> int:
    """Factor 1..5 según umbrales crecientes (4 umbrales)."""
    score = 1
    for t in thresholds:
        if value >= t:
            score += 1
    return min(5, score)
