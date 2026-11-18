"""Cliente LLM de CWP (API chat.completions de OpenAI).

Proveedores (LLM_PROVIDER):
  - ollama (por defecto): Ollama local vía su endpoint OpenAI-compatible
    (LLM_BASE_URL, p. ej. http://host.docker.internal:11434/v1) y LLM_MODEL.
  - openai: cualquier servidor OpenAI-compatible (vLLM, LM Studio, llama.cpp…).
  - azure: Azure AI Foundry / Azure OpenAI (stack original).
  - cloud: proveedores en la nube con clave en .env (Gemini, Qwen, OpenRouter), sin servidor
    local; ver llm_router.ensure_cloud_providers (CWP 3.1).
      1. AZURE_OPENAI_API_KEY en .env.
      2. Sin API key: DefaultAzureCredential / Managed Identity.

El nombre del módulo se conserva para no tocar a los consumidores.
"""
from __future__ import annotations

import re
from typing import Any

from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger(__name__)

_client: Any | None = None
_client_mode: str | None = None

COGNITIVE_SERVICES_SCOPE = "https://cognitiveservices.azure.com/.default"


def _is_gpt5_deployment(deployment: str | None = None) -> bool:
    if not settings.llm_is_azure:
        return False
    name = (deployment or settings.AZURE_OPENAI_DEPLOYMENT).lower()
    return "gpt-5" in name


def _token_limit_kwargs(max_tokens: int, deployment: str | None = None) -> dict[str, int]:
    """GPT-5 en Azure usa max_completion_tokens; modelos anteriores usan max_tokens."""
    if _is_gpt5_deployment(deployment):
        return {"max_completion_tokens": max_tokens}
    return {"max_tokens": max_tokens}


def _endpoint_normalized() -> str:
    return settings.AZURE_OPENAI_ENDPOINT.rstrip("/")


def _build_aad_client(endpoint: str, api_version: str) -> Any | None:
    from openai import AzureOpenAI

    try:
        from azure.identity import DefaultAzureCredential, ManagedIdentityCredential, get_bearer_token_provider

        uami_client_id = (getattr(settings, "AZURE_OPENAI_UAMI_CLIENT_ID", None) or "").strip()
        if uami_client_id:
            credential = ManagedIdentityCredential(client_id=uami_client_id)
            _mode = "aad_uami"
        else:
            credential = DefaultAzureCredential()
            _mode = "aad_default_credential"

        token_provider = get_bearer_token_provider(credential, COGNITIVE_SERVICES_SCOPE)
        global _client_mode
        _client_mode = _mode
        return AzureOpenAI(
            azure_endpoint=endpoint,
            api_version=api_version,
            azure_ad_token_provider=token_provider,
        )
    except Exception as exc:
        logger.warning("No se pudo inicializar Azure AD para Foundry", exc_info=exc)
        return None


def _build_openai_compatible_client() -> Any:
    """Cliente para Ollama / vLLM / cualquier endpoint OpenAI-compatible."""
    from openai import OpenAI

    global _client_mode
    _client_mode = settings.llm_provider
    return OpenAI(
        base_url=settings.LLM_BASE_URL.strip().rstrip("/"),
        api_key=(settings.LLM_API_KEY or "").strip() or "local",
        timeout=settings.LLM_REQUEST_TIMEOUT_S,
        max_retries=max(0, int(settings.LLM_MAX_RETRIES)),
    )


def get_llm_client():
    """Devuelve el cliente del proveedor configurado, o None si falta config."""
    global _client, _client_mode

    if not settings.llm_configured:
        return None

    if _client is not None:
        return _client

    if not settings.llm_is_azure:
        _client = _build_openai_compatible_client()
        return _client

    return _get_azure_client()


def get_azure_openai_client():
    """Alias histórico: devuelve el cliente del proveedor configurado."""
    return get_llm_client()


def _get_azure_client():
    global _client, _client_mode

    endpoint = _endpoint_normalized()
    api_version = settings.AZURE_OPENAI_API_VERSION

    if _client is not None:
        return _client

    from openai import AzureOpenAI

    api_key = (settings.AZURE_OPENAI_API_KEY or "").strip()
    if api_key:
        _client_mode = "api_key"
        _client = AzureOpenAI(
            azure_endpoint=endpoint,
            api_key=api_key,
            api_version=api_version,
        )
        return _client

    _client = _build_aad_client(endpoint, api_version)
    return _client


def reset_llm_client() -> None:
    """Descarta el cliente cacheado (tests o cambio de configuración)."""
    global _client, _client_mode
    _client = None
    _client_mode = None


def _cloud_status() -> dict[str, Any]:
    from app.core.database import SessionLocal
    from app.core.tenancy import system_scope
    from app.services.llm.llm_router import default_provider

    prov = None
    try:
        with system_scope():
            db = SessionLocal()
            try:
                prov = default_provider(db)
                model = (prov.models or [{}])[0].get("id") if prov is not None and prov.models else None
                endpoint = prov.base_url if prov is not None else None
                slug = prov.slug if prov is not None else None
            finally:
                db.close()
    except Exception:  # noqa: BLE001
        model = endpoint = slug = None
    return {
        "provider": "cloud",
        "configured": settings.llm_configured,
        "endpoint": endpoint,
        "deployment": f"{slug}:{model}" if slug and model else settings.LLM_DEFAULT_REF,
        "model": f"{slug}:{model}" if slug and model else settings.LLM_DEFAULT_REF,
        "fallback": settings.LLM_FALLBACK_REF or None,
        "providers_with_key": sorted(settings.cloud_api_keys),
        "api_version": None,
        "auth_mode": "api_key" if settings.cloud_api_keys else None,
        "client_ready": prov is not None,
    }


def llm_status() -> dict[str, Any]:
    if settings.llm_is_cloud:
        return _cloud_status()
    configured = settings.llm_configured
    if settings.llm_is_azure:
        has_key = bool((settings.AZURE_OPENAI_API_KEY or "").strip())
        endpoint = _endpoint_normalized() if configured else None
        auth_mode = "api_key" if has_key else ("aad" if configured else None)
        api_version = settings.AZURE_OPENAI_API_VERSION
    else:
        endpoint = settings.LLM_BASE_URL.strip().rstrip("/") if configured else None
        auth_mode = "none" if configured else None
        api_version = None
    return {
        "provider": settings.llm_provider,
        "configured": configured,
        "endpoint": endpoint,
        "deployment": settings.llm_default_model if configured else None,
        "model": settings.llm_default_model if configured else None,
        "api_version": api_version,
        "auth_mode": auth_mode,
        "client_ready": get_llm_client() is not None,
    }


def ping_llm() -> dict[str, Any]:
    """Completión mínima para validar conectividad."""
    status = llm_status()
    if settings.llm_is_cloud:
        if not status["configured"]:
            return {**status, "ok": False,
                    "error": "LLM en la nube sin clave: define GEMINI_API_KEY, QWEN_API_KEY u OPENROUTER_API_KEY"}
        try:
            r = chat_completion([{"role": "user", "content": "Responde solo: OK"}], temperature=0, max_tokens=64)
            text = strip_reasoning((r.choices[0].message.content or "")).strip()
            return {**status, "ok": True, "reply": text[:80], "auth_in_use": "api_key"}
        except Exception as exc:  # noqa: BLE001
            return {**status, "ok": False, "error": str(exc)[:500]}
    if not status["configured"]:
        missing = (
            "AZURE_OPENAI_ENDPOINT o AZURE_OPENAI_DEPLOYMENT"
            if settings.llm_is_azure
            else "LLM_BASE_URL o LLM_MODEL"
        )
        return {**status, "ok": False, "error": f"LLM no configurado (falta {missing})"}

    client = get_llm_client()
    if client is None:
        return {
            **status,
            "ok": False,
            "error": (
                "Sin credenciales LLM. En Docker: AZURE_OPENAI_API_KEY en .env. "
                "Fuera de Docker: az login con rol Cognitive Services OpenAI User. "
                "En Azure se recomienda Managed Identity, no API key en Key Vault."
            ),
        }

    try:
        response = client.chat.completions.create(
            model=settings.llm_default_model,
            messages=[
                {"role": "system", "content": "Eres un probe de conectividad. Responde en una palabra."},
                {"role": "user", "content": "Di OK"},
            ],
            temperature=0,
            # Los modelos locales con razonamiento gastan tokens antes de contestar.
            **_token_limit_kwargs(8 if settings.llm_is_azure else 256),
        )
        text = strip_reasoning((response.choices[0].message.content or "")).strip()
        return {**status, "ok": True, "reply": text, "auth_in_use": _client_mode}
    except Exception as exc:
        logger.error("Fallo ping LLM", extra_data={"provider": settings.llm_provider}, exc_info=exc)
        return {**status, "ok": False, "error": str(exc), "auth_in_use": _client_mode}


def chat_completion(
    messages: list[dict],
    *,
    tools: list[dict] | None = None,
    tool_choice: str | None = "auto",
    temperature: float = 0.2,
    max_tokens: int = 900,
    deployment: str | None = None,
    task: str | None = None,
):
    """Una ronda de chat completions (opcionalmente con tools).

    Multiempresa: el modelo («proveedor:modelo») se resuelve con el conector de IA
    configurable (llm_router): proveedor de la plataforma, plan y cuota de la empresa.
    Sin proveedores configurados en BD se usa la configuración clásica de .env.
    En modo nube (LLM_PROVIDER=cloud), un 429/5xx/timeout del modelo principal reintenta
    una vez con LLM_FALLBACK_REF.
    """
    resolved = _route(deployment, task=task)
    try:
        return _complete(resolved, messages, tools=tools, tool_choice=tool_choice,
                         temperature=temperature, max_tokens=max_tokens, deployment=deployment)
    except Exception as exc:  # noqa: BLE001
        fallback = (settings.LLM_FALLBACK_REF or "").strip()
        from app.services.llm.llm_router import split_ref_static

        fb_ok = split_ref_static(fallback)[0] in settings.cloud_api_keys if fallback else False
        if not (settings.llm_is_cloud and fb_ok and _is_transient(exc)):
            raise
        if resolved is not None and resolved.ref == fallback:
            raise
        logger.warning("LLM principal no disponible: se usa el de reserva",
                       extra_data={"principal": getattr(resolved, "ref", None), "reserva": fallback,
                                   "error": str(exc)[:300]})
        return _complete(_route(fallback), messages, tools=tools, tool_choice=tool_choice,
                         temperature=temperature, max_tokens=max_tokens, deployment=fallback)


def _is_transient(exc: Exception) -> bool:
    try:
        import openai
    except ImportError:  # pragma: no cover
        return False
    if isinstance(exc, (openai.RateLimitError, openai.APIConnectionError, openai.APITimeoutError,
                        openai.InternalServerError)):
        return True
    status = getattr(exc, "status_code", None)
    return isinstance(status, int) and (status == 429 or status >= 500)


def _complete(resolved, messages, *, tools, tool_choice, temperature, max_tokens, deployment):
    if resolved is not None and resolved.provider is not None:
        from app.services.llm.llm_router import client_for

        prov = resolved.provider
        client = client_for(prov)
        model = resolved.model
        is_azure = prov.kind == "azure"
        extra = dict(prov.extra or {}) if not is_azure else {}
        floor = int(extra.get("max_tokens_floor") or 0)
        limit = max(int(max_tokens), floor) if floor else int(max_tokens)
        kwargs: dict = {"model": model, "messages": messages, "temperature": temperature}
        kwargs.update({"max_completion_tokens": limit} if (is_azure and "gpt-5" in model.lower())
                      else {"max_tokens": limit})
        request = extra.get("request") or {}
        if isinstance(request, dict):
            kwargs.update({k: v for k, v in request.items() if k not in ("model", "messages")})
        if _is_gemini(prov):
            kwargs["messages"] = with_thought_signatures(messages)
        else:
            kwargs["messages"] = without_extra_content(messages)
    else:
        client = get_azure_openai_client()  # alias de get_llm_client (parcheable en tests)
        if client is None:
            raise RuntimeError(f"LLM ({settings.llm_provider}) no configurado o sin credenciales")
        model = (resolved.model if resolved is not None else "") or (deployment or "").strip() or settings.llm_default_model
        is_azure = settings.llm_is_azure
        kwargs = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            **_token_limit_kwargs(max_tokens, deployment=model),
        }
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = tool_choice or "auto"
    response = client.chat.completions.create(**kwargs)
    if not is_azure:
        _clean_reasoning(response)
    return response


# ─── Gemini 3: firmas de razonamiento en llamadas a herramientas ───
# Gemini devuelve una firma (extra_content.google.thought_signature) en la primera tool_call de
# cada turno y la exige de vuelta en el historial. tool_call_payload() la conserva; para turnos
# guardados sin firma (historial antiguo u otro proveedor) se usa el valor que la API documenta
# para saltarse la validación.
GEMINI_DUMMY_SIGNATURE = "skip_thought_signature_validator"


def _is_gemini(prov: Any) -> bool:
    return (getattr(prov, "preset", None) == "gemini" or getattr(prov, "slug", None) == "gemini"
            or "generativelanguage.googleapis.com" in (getattr(prov, "base_url", "") or ""))


def tool_call_payload(tc: Any) -> dict[str, Any]:
    """tool_call del SDK → dict para el historial, conservando campos extra del proveedor."""
    out: dict[str, Any] = {
        "id": tc.id,
        "type": "function",
        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
    }
    extra = getattr(tc, "extra_content", None)
    if extra is None:
        extra = (getattr(tc, "model_extra", None) or {}).get("extra_content")
    if extra:
        out["extra_content"] = extra if isinstance(extra, dict) else _to_dict(extra)
    return out


def _to_dict(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    return obj


def without_extra_content(messages: list[dict]) -> list[dict]:
    """Otros proveedores (p. ej. el de reserva tras un fallo de Gemini) no conocen extra_content."""
    out: list[dict] = []
    for m in messages:
        calls = m.get("tool_calls") if isinstance(m, dict) else None
        if calls and any(isinstance(c, dict) and "extra_content" in c for c in calls):
            m = dict(m)
            m["tool_calls"] = [{k: v for k, v in c.items() if k != "extra_content"} if isinstance(c, dict) else c
                               for c in calls]
        out.append(m)
    return out


def with_thought_signatures(messages: list[dict]) -> list[dict]:
    """Copia de los mensajes donde cada turno con tool_calls lleva firma en la primera llamada."""
    out: list[dict] = []
    for m in messages:
        calls = m.get("tool_calls") if isinstance(m, dict) else None
        if m.get("role") == "assistant" and calls:
            first = calls[0]
            sig = ((first.get("extra_content") or {}).get("google") or {}).get("thought_signature") \
                if isinstance(first, dict) else None
            if not sig and isinstance(first, dict):
                m = dict(m)
                fixed = dict(first)
                fixed["extra_content"] = {"google": {"thought_signature": GEMINI_DUMMY_SIGNATURE}}
                m["tool_calls"] = [fixed] + list(calls[1:])
        out.append(m)
    return out


def _route(deployment: str | None, task: str | None = None):
    """Resuelve proveedor/modelo y comprueba la cuota de la empresa (sesión corta).

    ``task``: chat | extraccion | ciclo | generacion | sintesis — sin deployment
    explícito, el router por tarea elige el modelo más eficiente (reglas + uso real).
    """
    from app.core.database import SessionLocal
    from app.services.llm.llm_router import check_quota, resolve

    db = SessionLocal()
    try:
        check_quota(db)
        if deployment or not task:
            return resolve(db, deployment)
        from app.services.llm.task_router import select_model_for_task

        return select_model_for_task(db, task)
    finally:
        db.close()


_THINK_RE = re.compile(r"<think>.*?</think>\s*", re.DOTALL | re.IGNORECASE)


def strip_reasoning(text: str) -> str:
    """Quita bloques <think>…</think> que algunos modelos locales dejan en content."""
    if not text or "<think" not in text.lower():
        return text
    cleaned = _THINK_RE.sub("", text)
    # Bloque abierto sin cerrar (respuesta truncada): se descarta el razonamiento.
    low = cleaned.lower()
    if "<think>" in low:
        cleaned = cleaned[: low.index("<think>")]
    return cleaned


def _clean_reasoning(response: Any) -> None:
    """El razonamiento no es respuesta: no debe llegar al usuario ni a la traza como prosa."""
    try:
        for choice in response.choices or []:
            msg = getattr(choice, "message", None)
            content = getattr(msg, "content", None) if msg is not None else None
            if isinstance(content, str) and content:
                msg.content = strip_reasoning(content)
    except Exception:  # noqa: BLE001 — limpieza best-effort
        logger.debug("No se pudo limpiar el razonamiento de la respuesta")
