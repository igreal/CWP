"""Comprobaciones de arranque: configuración obligatoria en production.

Varias variables existían en código y nunca llegaron a PRO por la pipeline
(AZURE_STORAGE_*, KIRIL_SEED_CICLO_ENSAYO…). Este módulo es la lista canónica
de lo que production exige: si falta algo, el arranque FALLA en voz alta en
vez de degradar en silencio (fail-closed).

Notas:
- JWT_SECRET y DATABASE_URL ya se validan en Settings (forbid_dev_defaults_in_production).
- KIRIL_SEED_CICLO_ENSAYO no es obligatoria: es una decisión (sembrar o no el
  agente de ensayo en PRO). Va en la pipeline para que la decisión sea visible,
  pero su ausencia equivale a "no sembrar", que es un estado válido.
- RUNS_TICK_TOKEN solo es obligatoria si el ticker en proceso está apagado:
  el invariante es "al menos un mecanismo de despertar", no el token en sí.
"""
from __future__ import annotations

from app.core.config import settings


def production_config_errors() -> list[str]:
    """Lista de errores de configuración obligatoria en production."""
    errors: list[str] = []

    local_storage = bool((settings.LOCAL_STORAGE_ROOT or "").strip()) and (
        (settings.RUN_FILES_BACKEND or "auto").strip().lower() in ("auto", "local")
    )
    if not local_storage and not (
        (settings.AZURE_STORAGE_CONNECTION_STRING or "").strip()
        or (settings.AZURE_STORAGE_ACCOUNT_URL or "").strip()
    ):
        errors.append(
            "AZURE_STORAGE_CONNECTION_STRING (o AZURE_STORAGE_ACCOUNT_URL, o LOCAL_STORAGE_ROOT): sin almacén de "
            "ficheros de ciclos los binarios irían a memoria y se perderían al reciclar la réplica."
        )

    # Invariante: debe existir al menos un mecanismo de despertar esperas. Con el
    # ticker en proceso activo (default, y ca-kiril-be-pro tiene minReplicas: 1)
    # el tick externo es opcional; sin ticker, el token pasa a ser obligatorio.
    if not settings.RUNS_TICKER_ENABLED and not (settings.RUNS_TICK_TOKEN or "").strip():
        errors.append(
            "RUNS_TICK_TOKEN: con RUNS_TICKER_ENABLED=false el POST /api/runs/tick externo es "
            "el único mecanismo de despertar esperas, y sin token devuelve 403 siempre."
        )

    if not settings.llm_configured:
        vars_ = (
            "AZURE_OPENAI_ENDPOINT / AZURE_OPENAI_DEPLOYMENT"
            if settings.llm_is_azure
            else "LLM_BASE_URL / LLM_MODEL"
        )
        errors.append(
            f"{vars_}: sin LLM configurado ningún agente puede responder ni ejecutar ciclos."
        )

    if settings.MICROSOFT_OAUTH_ENABLED and not settings.microsoft_oauth_configured:
        errors.append(
            "MICROSOFT_CLIENT_SECRET / MICROSOFT_REDIRECT_URI (o PUBLIC_BACKEND_BASE_URL): "
            "OAuth de Microsoft está habilitado pero falta el secret del Key Vault o la "
            "URI de callback registrada en Entra."
        )

    return errors


def ensure_production_config() -> None:
    """Falla el arranque si falta configuración obligatoria en production."""
    if settings.ENVIRONMENT != "production":
        return
    errors = production_config_errors()
    if errors:
        detail = "\n".join(f"  - {e}" for e in errors)
        raise RuntimeError(
            f"Configuración obligatoria ausente en production ({len(errors)}):\n{detail}\n"
            "Revisa el variable group Kiril-Infrastructure y la pipeline de despliegue."
        )
