"""Conector de IA configurable: proveedores de la plataforma y modelo por empresa/agente.

Referencia de modelo: ``"<proveedor>:<modelo>"`` (p. ej. ``openai:gpt-4.1-mini``,
``local:gpt-oss:20b``, ``gemini:gemini-2.5-flash``). Un nombre sin proveedor es un
modelo del proveedor por defecto (compatibilidad con instalaciones anteriores).

Resolución del modelo de una llamada:
  1. el del agente (``agents.llm_deployment``), si el plan lo permite;
  2. el de la empresa (``tenants.llm_default``);
  3. el del proveedor por defecto de la plataforma (primer modelo) o LLM_MODEL.

Todos los proveedores OpenAI-compatibles comparten cliente (OpenAI, Qwen/DashScope,
Gemini, Anthropic, Mistral, DeepSeek, OpenRouter, vLLM, Ollama…); Azure OpenAI usa el
suyo. Las claves son de la plataforma, cifradas en BD.

Cuotas: si el plan de la empresa fija ``monthly_tokens``, se bloquea al superarlo.
"""
from __future__ import annotations

import fnmatch
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import decrypt_str, encrypt_str
from app.core.logger import get_logger

logger = get_logger(__name__)

# ─────────────────────────── presets ───────────────────────────
# Modelos y precios (USD / 1M tokens) de referencia: el operador los edita en la consola.
PRESETS: dict[str, dict[str, Any]] = {
    "local": {
        "name": "Servidor local (Ollama / vLLM)", "kind": "openai",
        "base_url": "http://host.docker.internal:11434/v1", "needs_key": False,
        "models": [{"id": "gpt-oss:20b", "label": "gpt-oss 20B (local)", "input_per_1m": 0, "output_per_1m": 0},
                   {"id": "gpt-oss:120b", "label": "gpt-oss 120B (local)", "input_per_1m": 0, "output_per_1m": 0}],
    },
    "openai": {
        "name": "OpenAI (ChatGPT)", "kind": "openai", "base_url": "https://api.openai.com/v1", "needs_key": True,
        "models": [{"id": "gpt-4.1-mini", "label": "GPT-4.1 mini", "input_per_1m": 0.4, "output_per_1m": 1.6},
                   {"id": "gpt-4.1", "label": "GPT-4.1", "input_per_1m": 2.0, "output_per_1m": 8.0}],
    },
    # Precios de referencia (USD/1M, tramo más bajo, oct-2026). Revisar en la consola de cada proveedor.
    "qwen": {
        "name": "Qwen (Alibaba Cloud Model Studio)", "kind": "openai",
        "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "needs_key": True,
        "models": [{"id": "qwen3.8-flash", "label": "Qwen 3.8 Flash", "input_per_1m": 0.15, "output_per_1m": 0.47},
                   {"id": "qwen3.7-flash", "label": "Qwen 3.7 Flash (≤32K)", "input_per_1m": 0.03, "output_per_1m": 0.13},
                   {"id": "qwen3.7-plus", "label": "Qwen 3.7 Plus", "input_per_1m": 0.4, "output_per_1m": 1.6}],
    },
    "gemini": {
        "name": "Google Gemini", "kind": "openai",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/", "needs_key": True,
        "models": [{"id": "gemini-3.1-flash-lite", "label": "Gemini 3.1 Flash-Lite", "input_per_1m": 0.25, "output_per_1m": 1.5},
                   {"id": "gemini-3.5-flash-lite", "label": "Gemini 3.5 Flash-Lite", "input_per_1m": 0.3, "output_per_1m": 2.5},
                   {"id": "gemini-3.8-flash", "label": "Gemini 3.8 Flash", "input_per_1m": 0.75, "output_per_1m": 3.75}],
    },
    "anthropic": {
        "name": "Anthropic (Claude)", "kind": "openai", "base_url": "https://api.anthropic.com/v1/", "needs_key": True,
        "models": [],
    },
    "mistral": {
        "name": "Mistral AI", "kind": "openai", "base_url": "https://api.mistral.ai/v1", "needs_key": True,
        "models": [{"id": "mistral-small-latest", "label": "Mistral Small", "input_per_1m": 0.1, "output_per_1m": 0.3},
                   {"id": "mistral-large-latest", "label": "Mistral Large", "input_per_1m": 2.0, "output_per_1m": 6.0}],
    },
    "deepseek": {
        "name": "DeepSeek", "kind": "openai", "base_url": "https://api.deepseek.com/v1", "needs_key": True,
        "models": [{"id": "deepseek-chat", "label": "DeepSeek Chat", "input_per_1m": 0.27, "output_per_1m": 1.1}],
    },
    "openrouter": {
        "name": "OpenRouter (multi-proveedor)", "kind": "openai", "base_url": "https://openrouter.ai/api/v1",
        "needs_key": True, "models": [],
    },
    "azure": {
        "name": "Azure OpenAI", "kind": "azure", "base_url": "", "needs_key": True, "api_version": "2024-10-21",
        "models": [],
    },
    "custom": {
        "name": "Otro servidor OpenAI-compatible", "kind": "openai", "base_url": "", "needs_key": False, "models": [],
    },
}


class LlmQuotaExceeded(RuntimeError):
    """La empresa ha agotado los tokens de IA de su plan este mes."""


class LlmModelNotAllowed(RuntimeError):
    """El modelo no está disponible en el plan de la empresa."""


@dataclass
class ResolvedModel:
    ref: str                    # proveedor:modelo (o nombre legado)
    model: str                  # nombre que se envía a la API
    provider: Any | None        # LlmProvider o None (modo legado: configuración de .env)


# ─────────────────────────── utilidades ───────────────────────────


def split_ref(ref: str | None) -> tuple[Optional[str], str]:
    """«openai:gpt-4.1» → ("openai", "gpt-4.1"); «local:gpt-oss:20b» → ("local", "gpt-oss:20b")."""
    raw = (ref or "").strip()
    if not raw:
        return None, ""
    head, sep, tail = raw.partition(":")
    if sep and head and _is_provider_slug(head):
        return head, tail
    return None, raw


_provider_slugs_cache: tuple[float, set[str]] = (0.0, set())


def _is_provider_slug(slug: str) -> bool:
    global _provider_slugs_cache
    now = time.monotonic()
    if now - _provider_slugs_cache[0] > 30:
        slugs: set[str] = set(PRESETS)
        try:
            from app.core.database import SessionLocal
            from app.core.tenancy import system_scope
            from app.models.tenant import LlmProvider

            with system_scope():
                db = SessionLocal()
                try:
                    slugs |= {p.slug for p in db.query(LlmProvider).all()}
                finally:
                    db.close()
        except Exception:  # noqa: BLE001
            pass
        _provider_slugs_cache = (now, slugs)
    return slug in _provider_slugs_cache[1]


def model_allowed(ref: str, patterns: list[str] | None) -> bool:
    if patterns is None:
        return True
    if not patterns:
        return False
    return any(p == "*" or fnmatch.fnmatchcase(ref, p) for p in patterns)


def provider_api_key(p: Any) -> str | None:
    return decrypt_str(getattr(p, "api_key_enc", None))


def set_provider_api_key(p: Any, key: str | None) -> None:
    p.api_key_enc = encrypt_str(key) if key else None


# ─────────────────────────── proveedores ───────────────────────────


def ensure_platform_providers(db: Session) -> None:
    """Arranque: si no hay proveedores, crea «local» desde LLM_BASE_URL/LLM_MODEL (compatibilidad)."""
    from app.models.tenant import LlmProvider

    if settings.llm_is_cloud:
        ensure_cloud_providers(db)
        return
    if db.query(LlmProvider).count():
        _sync_local_provider_from_env(db)
        return
    if settings.llm_is_azure:
        p = LlmProvider(slug="azure", name="Azure OpenAI", kind="azure", preset="azure",
                        base_url=settings.AZURE_OPENAI_ENDPOINT, api_version=settings.AZURE_OPENAI_API_VERSION,
                        models=[{"id": settings.AZURE_OPENAI_DEPLOYMENT, "label": settings.AZURE_OPENAI_DEPLOYMENT}],
                        extra={}, enabled=True, is_default=True)
        set_provider_api_key(p, settings.AZURE_OPENAI_API_KEY or None)
    else:
        model = settings.llm_default_model or "gpt-oss:20b"
        p = LlmProvider(slug="local", name="Servidor local", kind="openai", preset="local",
                        base_url=settings.LLM_BASE_URL.strip().rstrip("/"),
                        models=[{"id": model, "label": model, "input_per_1m": 0, "output_per_1m": 0}],
                        extra={}, enabled=True, is_default=True)
        key = (settings.LLM_API_KEY or "").strip()
        set_provider_api_key(p, key if key and key not in ("ollama", "local") else None)
    db.add(p)
    db.commit()
    sync_provider_prices(db, p)
    logger.info("Proveedor de IA inicial creado", extra_data={"slug": p.slug})


def cloud_request_defaults(slug: str) -> dict[str, Any]:
    """Parámetros extra por proveedor que abaratan las llamadas (razonamiento acotado)."""
    if slug == "gemini":
        return {"reasoning_effort": settings.LLM_REASONING_EFFORT or "low"}
    if slug == "qwen":
        return {"extra_body": {"enable_thinking": bool(settings.QWEN_ENABLE_THINKING)}}
    return {}


def ensure_cloud_providers(db: Session) -> list[str]:
    """LLM_PROVIDER=cloud: proveedores con clave en el entorno, predeterminado y sin «local».

    Idempotente en cada arranque: crea o actualiza Gemini/Qwen/OpenRouter con la clave de .env,
    añade los modelos de referencia que falten (sin borrar los dados de alta en la consola),
    pone como predeterminado el proveedor de LLM_DEFAULT_REF con ese modelo el primero y
    desactiva el proveedor local. Devuelve los slugs activos.
    """
    from app.models.tenant import LlmProvider

    keys = settings.cloud_api_keys
    if not keys:
        logger.warning("LLM_PROVIDER=cloud sin claves: define GEMINI_API_KEY, QWEN_API_KEY u OPENROUTER_API_KEY")
    default_slug, default_model = split_ref_static(settings.LLM_DEFAULT_REF)
    if default_slug not in keys:
        default_slug = next(iter(keys), None)
        default_model = None
    active: list[str] = []
    for slug, key in keys.items():
        preset = PRESETS[slug]
        p = db.query(LlmProvider).filter(LlmProvider.slug == slug).first()
        if p is None:
            p = LlmProvider(slug=slug, name=preset["name"], kind=preset["kind"], preset=slug,
                            base_url=preset["base_url"], models=[], extra={}, enabled=True, is_default=False)
            db.add(p)
        if slug == "qwen" and settings.QWEN_BASE_URL.strip():
            p.base_url = settings.QWEN_BASE_URL.strip().rstrip("/")
        elif not p.base_url:
            p.base_url = preset["base_url"]
        if provider_api_key(p) != key:
            set_provider_api_key(p, key)
        models = [dict(m) for m in (p.models or [])]
        have = {m.get("id") for m in models}
        models += [dict(m) for m in preset["models"] if m["id"] not in have]
        if slug == default_slug:
            want = default_model or (models[0]["id"] if models else None)
            if want and want not in {m.get("id") for m in models}:
                models.insert(0, {"id": want, "label": want})
            if want:
                models = [m for m in models if m.get("id") == want] + [m for m in models if m.get("id") != want]
        p.models = models
        extra = dict(p.extra or {})
        if "request" not in extra:
            extra["request"] = cloud_request_defaults(slug)
        if slug in ("gemini", "qwen") and "max_tokens_floor" not in extra:
            extra["max_tokens_floor"] = int(settings.LLM_REASONING_MAX_TOKENS_FLOOR)
        p.extra = extra
        p.enabled = True
        active.append(slug)
    db.flush()  # los recién creados también entran en el reparto de «predeterminado»
    for p in db.query(LlmProvider).all():
        p.is_default = p.slug == default_slug
        if p.slug == "local" and p.enabled:
            p.enabled = False
            logger.info("Proveedor local desactivado (LLM_PROVIDER=cloud)")
        elif p.slug not in keys and p.slug in ("gemini", "qwen", "openrouter") and p.enabled \
                and not provider_api_key(p):
            p.enabled = False  # sin clave (ni en .env ni guardada en la consola) no puede responder
    db.commit()
    for p in db.query(LlmProvider).filter(LlmProvider.slug.in_(active)).all():
        sync_provider_prices(db, p)
    reset_clients()
    global _provider_slugs_cache
    _provider_slugs_cache = (0.0, set())
    logger.info("Proveedores de IA en la nube", extra_data={"activos": active, "predeterminado": default_slug,
                                                            "modelo": default_model})
    return active


def split_ref_static(ref: str | None) -> tuple[Optional[str], str]:
    """Como split_ref pero solo con los presets (sin BD): para la configuración de arranque."""
    raw = (ref or "").strip()
    head, sep, tail = raw.partition(":")
    if sep and head in PRESETS:
        return head, tail
    return None, raw


def _sync_local_provider_from_env(db: Session) -> None:
    """Instalación propia: LLM_MODEL/LLM_BASE_URL de .env mandan sobre el proveedor «local».

    `./cwp-mac.sh modelo <tag>` cambia LLM_MODEL y reinicia el backend: el modelo pasa a ser el
    primero (predeterminado) del proveedor local, conservando los demás modelos dados de alta.
    """
    from app.models.tenant import LlmProvider

    if settings.llm_is_azure:
        return
    p = db.query(LlmProvider).filter(LlmProvider.slug == "local").first()
    model = (settings.llm_default_model or "").strip()
    if p is None or not model:
        return
    models = list(p.models or [])
    changed = False
    first = models[0].get("id") if models else None
    if first != model:
        rest = [m for m in models if m.get("id") != model]
        current = next((m for m in models if m.get("id") == model), None)
        models = [current or {"id": model, "label": model, "input_per_1m": 0, "output_per_1m": 0}] + rest
        p.models = models
        changed = True
    base = (settings.LLM_BASE_URL or "").strip().rstrip("/")
    if base and p.base_url != base:
        p.base_url = base
        changed = True
    if changed:
        db.commit()
        sync_provider_prices(db, p)
        reset_clients()
        logger.info("Proveedor local sincronizado con .env", extra_data={"modelo": model, "base_url": base})


def sync_provider_prices(db: Session, provider: Any) -> int:
    """Tarifas de los modelos del proveedor al catálogo versionado (coste por empresa)."""
    from decimal import Decimal

    from app.models.llm_usage import LlmPriceVersion

    n = 0
    for m in provider.models or []:
        if m.get("input_per_1m") is None or m.get("output_per_1m") is None:
            continue
        dep = f"{provider.slug}:{m['id']}"
        inp, out = Decimal(str(m["input_per_1m"])), Decimal(str(m["output_per_1m"]))
        cur = (
            db.query(LlmPriceVersion)
            .filter(LlmPriceVersion.deployment == dep, LlmPriceVersion.effective_to.is_(None))
            .first()
        )
        if cur and cur.input_per_1m == inp and cur.output_per_1m == out:
            continue
        now = datetime.utcnow()
        if cur:
            cur.effective_to = now
        db.add(LlmPriceVersion(deployment=dep, input_per_1m=inp, output_per_1m=out, currency="USD",
                               effective_from=now if cur else datetime(2026, 1, 1)))
        n += 1
    if n:
        db.commit()
    return n


def list_providers(db: Session, *, enabled_only: bool = True) -> list[Any]:
    from app.models.tenant import LlmProvider

    q = db.query(LlmProvider)
    if enabled_only:
        q = q.filter(LlmProvider.enabled.is_(True))
    return q.order_by(LlmProvider.is_default.desc(), LlmProvider.name).all()


def default_provider(db: Session) -> Any | None:
    provs = list_providers(db)
    return next((p for p in provs if p.is_default), provs[0] if provs else None)


def all_model_refs(db: Session) -> list[dict[str, Any]]:
    out = []
    for p in list_providers(db):
        for m in p.models or []:
            out.append({"ref": f"{p.slug}:{m['id']}", "provider": p.slug, "provider_name": p.name,
                        "model": m["id"], "label": m.get("label") or m["id"],
                        "input_per_1m": m.get("input_per_1m"), "output_per_1m": m.get("output_per_1m")})
    return out


# ─────────────────────────── empresa y plan ───────────────────────────


def _tenant_and_plan(db: Session):
    from app.core.tenancy import current_tenant_id
    from app.models.tenant import Plan, Tenant

    tid = current_tenant_id()
    if not tid:
        return None, None
    t = db.get(Tenant, tid)
    plan = db.get(Plan, t.plan_id) if t is not None and t.plan_id else None
    return t, plan


def allowed_patterns(db: Session) -> list[str] | None:
    """None = sin restricción (empresa sin plan: instalación propia o empresa de la casa)."""
    _, plan = _tenant_and_plan(db)
    if plan is None:
        return None
    return list(plan.allowed_models or [])


def models_for_tenant(db: Session) -> list[dict[str, Any]]:
    pats = allowed_patterns(db)
    return [m for m in all_model_refs(db) if model_allowed(m["ref"], pats)]


def tenant_default_ref(db: Session) -> str | None:
    t, _ = _tenant_and_plan(db)
    if t is not None and t.llm_default:
        return t.llm_default
    allowed = models_for_tenant(db)
    p = default_provider(db)
    if p is not None:
        for m in allowed:
            if m["provider"] == p.slug:
                return m["ref"]
    return allowed[0]["ref"] if allowed else None


# ─────────────────────────── resolución y cliente ───────────────────────────


def resolve(db: Session, requested: str | None) -> ResolvedModel:
    from app.models.tenant import LlmProvider

    ref = (requested or "").strip() or (tenant_default_ref(db) or "")
    slug, model = split_ref(ref)
    if settings.llm_is_cloud:
        ref, slug, model = _cloud_remap(db, ref, slug, model)
    if slug is None:
        prov = default_provider(db)
        if prov is None:
            # Sin proveedores en BD: configuración clásica de .env
            return ResolvedModel(ref=model or settings.llm_default_model, model=model or settings.llm_default_model,
                                 provider=None)
        model = model or ((prov.models or [{}])[0].get("id") or settings.llm_default_model)
        ref = f"{prov.slug}:{model}"
        slug = prov.slug
    prov = db.query(LlmProvider).filter(LlmProvider.slug == slug).first()
    if prov is None or not prov.enabled:
        raise LlmModelNotAllowed(f"El proveedor de IA «{slug}» no está disponible")
    if not model_allowed(ref, allowed_patterns(db)):
        raise LlmModelNotAllowed(f"El modelo {ref} no está incluido en el plan de la empresa")
    return ResolvedModel(ref=ref, model=model, provider=prov)


def _cloud_remap(db: Session, ref: str, slug: Optional[str], model: str) -> tuple[str, Optional[str], str]:
    """Modo nube: referencias heredadas del servidor local (agentes o empresas importados del ZGX,
    «local:gpt-oss:120b» o «gpt-oss:120b» sin proveedor) pasan al modelo predeterminado."""
    from app.models.tenant import LlmProvider

    if slug is not None:
        prov = db.query(LlmProvider).filter(LlmProvider.slug == slug).first()
        if prov is not None and prov.enabled:
            return ref, slug, model
    else:
        prov = default_provider(db)
        if prov is None or not model or model in {m.get("id") for m in (prov.models or [])}:
            return ref, slug, model
    fallback = default_provider(db)
    if fallback is None or not fallback.models:
        return ref, slug, model
    new_model = fallback.models[0]["id"]
    logger.info("Modelo no disponible en modo nube: se usa el predeterminado",
                extra_data={"pedido": ref, "usado": f"{fallback.slug}:{new_model}"})
    return f"{fallback.slug}:{new_model}", fallback.slug, new_model


_clients: dict[str, Any] = {}
_clients_lock = threading.Lock()


def client_for(provider: Any):
    key = f"{provider.id}:{provider.updated_at}"
    with _clients_lock:
        c = _clients.get(key)
        if c is not None:
            return c
        api_key = provider_api_key(provider)
        if provider.kind == "azure":
            from openai import AzureOpenAI

            c = AzureOpenAI(azure_endpoint=(provider.base_url or "").rstrip("/"), api_key=api_key,
                            api_version=provider.api_version or "2024-10-21",
                            timeout=settings.LLM_REQUEST_TIMEOUT_S, max_retries=max(0, int(settings.LLM_MAX_RETRIES)))
        else:
            from openai import OpenAI

            c = OpenAI(base_url=(provider.base_url or "").rstrip("/"), api_key=api_key or "local",
                       default_headers=(provider.extra or {}).get("headers") or None,
                       timeout=settings.LLM_REQUEST_TIMEOUT_S, max_retries=max(0, int(settings.LLM_MAX_RETRIES)))
        _clients[key] = c
        return c


def reset_clients() -> None:
    with _clients_lock:
        _clients.clear()


# ─────────────────────────── cuotas ───────────────────────────

_usage_cache: dict[str, tuple[float, int]] = {}


def month_tokens(db: Session, tenant_id: str) -> int:
    from app.models.llm_usage import LlmUsageEvent

    start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    total = (
        db.query(func.coalesce(func.sum(LlmUsageEvent.total_tokens), 0))
        .filter(LlmUsageEvent.created_at >= start, LlmUsageEvent.dry_run.is_(False))
        .scalar()
    )
    return int(total or 0)


def check_quota(db: Session) -> None:
    t, plan = _tenant_and_plan(db)
    if t is None or plan is None or not plan.monthly_tokens:
        return
    now = time.monotonic()
    hit = _usage_cache.get(str(t.id))
    if hit and now - hit[0] < 30:
        used = hit[1]
    else:
        used = month_tokens(db, str(t.id))
        _usage_cache[str(t.id)] = (now, used)
    if used >= int(plan.monthly_tokens):
        raise LlmQuotaExceeded(
            f"La empresa ha consumido los {plan.monthly_tokens:,} tokens de IA de su plan este mes. "
            "Amplía el plan o espera al mes siguiente.".replace(",", ".")
        )


def ping_provider(provider: Any, model: str | None = None) -> dict[str, Any]:
    model = model or ((provider.models or [{}])[0].get("id") if provider.models else None)
    if not model:
        return {"ok": False, "error": "El proveedor no tiene modelos configurados"}
    try:
        r = client_for(provider).chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Responde solo: OK"}],
            max_tokens=256, temperature=0,
        )
        from app.services.llm.foundry_client import strip_reasoning

        return {"ok": True, "model": model, "reply": strip_reasoning(r.choices[0].message.content or "").strip()[:80]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "model": model, "error": str(exc)[:500]}


def discover_models(provider: Any) -> list[str]:
    """Modelos que anuncia el servidor (GET /models), si lo soporta."""
    try:
        return sorted({m.id for m in client_for(provider).models.list().data if getattr(m, "id", None)})
    except Exception:  # noqa: BLE001
        return []
