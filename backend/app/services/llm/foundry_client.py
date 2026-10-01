"""Cliente LLM de CWP (API chat.completions de OpenAI).

Proveedores (LLM_PROVIDER):
  - ollama (por defecto): Ollama local vía su endpoint OpenAI-compatible
    (LLM_BASE_URL, p. ej. http://host.docker.internal:11434/v1) y LLM_MODEL.
  - openai: cualquier servidor OpenAI-compatible (vLLM, LM Studio, llama.cpp…).
  - azure: Azure AI Foundry / Azure OpenAI (stack original).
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


def llm_status() -> dict[str, Any]:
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
):
    """Una ronda de chat completions (opcionalmente con tools).

    Multiempresa: el modelo («proveedor:modelo») se resuelve con el conector de IA
    configurable (llm_router): proveedor de la plataforma, plan y cuota de la empresa.
    Sin proveedores configurados en BD se usa la configuración clásica de .env.
    """
    resolved = _route(deployment)
    if resolved is not None and resolved.provider is not None:
        from app.services.llm.llm_router import client_for

        prov = resolved.provider
        client = client_for(prov)
        model = resolved.model
        is_azure = prov.kind == "azure"
        kwargs: dict = {"model": model, "messages": messages, "temperature": temperature}
        kwargs.update({"max_completion_tokens": max_tokens} if (is_azure and "gpt-5" in model.lower())
                      else {"max_tokens": max_tokens})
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


def _route(deployment: str | None):
    """Resuelve proveedor/modelo y comprueba la cuota de la empresa (sesión corta)."""
    from app.core.database import SessionLocal
    from app.services.llm.llm_router import check_quota, resolve

    db = SessionLocal()
    try:
        check_quota(db)
        return resolve(db, deployment)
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
