from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings
from typing import List
import os

# PostgreSQL local (ZGX / Docker). SQL Server sigue soportado vía DATABASE_URL mssql+pyodbc://…
_DEFAULT_LOCAL_DATABASE_URL = "postgresql+psycopg://cwp:cwp@127.0.0.1:5433/cwp"

LLM_PROVIDERS = ("ollama", "openai", "azure", "cloud")
_DEFAULT_DEV_JWT_SECRET = "a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6q7r8s9t0u1v2w3x4y5z6"


class Settings(BaseSettings):
    DATABASE_URL: str = Field(default=_DEFAULT_LOCAL_DATABASE_URL)
    REDIS_URL: str = "redis://127.0.0.1:6385/0"
    REDIS_PASSWORD: str = ""

    JWT_SECRET: str = Field(default=_DEFAULT_DEV_JWT_SECRET)
    # CWP10 · coedición: firma de los tokens del servidor collab (vacío = JWT_SECRET).
    COLLAB_SECRET: str = ""
    COLLAB_PUBLIC_URL: str = "/collab"
    COLLAB_TOKEN_MINUTES: int = 60
    # CWP10 · ONLYOFFICE Docs Community (perfil «office» de docker compose). Desactivado por defecto.
    ONLYOFFICE_ENABLED: bool = False
    ONLYOFFICE_PUBLIC_URL: str = ""  # lo carga el navegador: api.js del Document Server
    ONLYOFFICE_INTERNAL_URL: str = "http://onlyoffice"  # desde el backend (descarga de lo guardado)
    ONLYOFFICE_JWT_SECRET: str = ""  # vacío = JWT_SECRET
    CWP_INTERNAL_BASE_URL: str = "http://backend:8000"  # desde el Document Server hacia CWP
    # Segunda firma de las apps de departamento: admin de plataforma o este permiso de rol.
    DEPARTMENT_APPS_APPROVER_PERMISSION: str = "agents.manage"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    PASSWORD_RESET_TOKEN_EXPIRE_SECONDS: int = 3600
    MAGIC_LINK_TOKEN_EXPIRE_SECONDS: int = 900

    ENVIRONMENT: str = "development"
    APP_SECURITY_MODE: str = "development"
    ALLOWED_ORIGINS: str = "http://127.0.0.1:5179,http://localhost:5179"
    FRONTEND_BASE_URL: str = ""
    PUBLIC_BACKEND_BASE_URL: str = ""

    # Microsoft Entra ID (OAuth). El secret vive en Key Vault / variable group.
    MICROSOFT_OAUTH_ENABLED: bool = False
    MICROSOFT_CLIENT_ID: str = "dcf1bffd-bee5-4dde-8b43-ce4ae3e14269"
    MICROSOFT_CLIENT_SECRET: str = ""
    MICROSOFT_TENANT_ID: str = "d3d45794-9ce0-4990-bc7a-28accd780b17"
    MICROSOFT_REDIRECT_URI: str = ""
    MICROSOFT_ALLOWED_DOMAIN: str = ""
    MICROSOFT_SUCCESS_REDIRECT_URL: str = ""
    MICROSOFT_SCOPES: str = "openid profile email offline_access User.Read"
    MICROSOFT_AUTO_PROVISION: bool = True
    MICROSOFT_DEFAULT_ROLE: str = "operador"

    # Organización que aparece en el system prompt de los agentes.
    CWP_ORG_NAME: str = "Cognition Workers"

    # Proveedor LLM: ollama (local, por defecto) · openai (cualquier API compatible:
    # vLLM, LM Studio, llama.cpp…) · azure (Azure OpenAI / AI Foundry, stack original).
    LLM_PROVIDER: str = "ollama"
    # Endpoint OpenAI-compatible. Ollama expone /v1 en el puerto 11434.
    LLM_BASE_URL: str = "http://host.docker.internal:11434/v1"
    # Ollama ignora la clave, pero el SDK exige una no vacía.
    LLM_API_KEY: str = "ollama"
    # Modelo por defecto de la plataforma (p. ej. «gpt-oss:120b», «qwen3:30b-a3b»).
    # Cada agente puede fijar otro en su ficha (campo llm_deployment).
    LLM_MODEL: str = ""
    # Los modelos locales grandes tardan: timeout por petición (s).
    LLM_REQUEST_TIMEOUT_S: float = 600
    # Reintentos del SDK ante 5xx/timeouts (el motor ya hace uno propio).
    LLM_MAX_RETRIES: int = 1

    # LLM en la nube sin servidor local (LLM_PROVIDER=cloud, CWP 3.1). Al arrancar se dan de alta
    # los proveedores con clave (Gemini, Qwen, OpenRouter) y se desactiva el proveedor «local».
    # Referencias «proveedor:modelo»; la de reserva se usa ante 429/5xx/timeouts del principal.
    LLM_DEFAULT_REF: str = "gemini:gemini-3.1-flash-lite"
    LLM_FALLBACK_REF: str = ""
    GEMINI_API_KEY: str = ""
    QWEN_API_KEY: str = Field(default="", validation_alias=AliasChoices("QWEN_API_KEY", "DASHSCOPE_API_KEY"))
    # Model Studio internacional (Singapur). China continental: https://dashscope.aliyuncs.com/compatible-mode/v1
    QWEN_BASE_URL: str = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    OPENROUTER_API_KEY: str = ""
    # Gemini 3 no permite apagar el razonamiento: «low» lo acota (se factura como salida).
    LLM_REASONING_EFFORT: str = "low"
    # Qwen híbridos: sin razonamiento por defecto (más barato y rápido).
    QWEN_ENABLE_THINKING: bool = False
    # Suelo de max_tokens en modelos con razonamiento: el razonamiento consume del mismo cupo y
    # sin suelo una llamada de 600 tokens puede volver vacía. Solo se paga lo que se usa.
    LLM_REASONING_MAX_TOKENS_FLOOR: int = 4096

    # Azure OpenAI / AI Foundry (LLM en cloud) — solo con LLM_PROVIDER=azure.
    # AZURE_OPENAI_DEPLOYMENT es internamente el «modelo por defecto» de plataforma:
    # con proveedor local se rellena desde LLM_MODEL (ver sync_llm_model).
    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_API_KEY: str = ""  # opcional en Docker local; en Azure preferir Managed Identity
    AZURE_OPENAI_DEPLOYMENT: str = "gpt-4.1-mini"
    AZURE_OPENAI_API_VERSION: str = "2024-10-21"
    AZURE_OPENAI_UAMI_CLIENT_ID: str = ""  # opcional; user-assigned managed identity en Azure

    # MCP externos (servidores en mcp-servers/)
    MCP_LIVE_ENABLED: bool = False
    MCP_DEFAULT_HOST: str = "host.docker.internal"

    # Motor conversacional (inbox). Alias NPL_* por despliegues que aún no rotaron env.
    CHAT_LLM_ENABLED: bool = Field(
        default=True,
        validation_alias=AliasChoices("CHAT_LLM_ENABLED", "NPL_LLM_ENABLED"),
    )
    CHAT_LLM_MAX_TOOL_ROUNDS: int = Field(
        default=5,
        validation_alias=AliasChoices("CHAT_LLM_MAX_TOOL_ROUNDS", "NPL_LLM_MAX_TOOL_ROUNDS"),
    )
    CHAT_LLM_MAX_TOOLS_PER_ROUND: int = Field(default=8)
    CHAT_LLM_MAX_TOKENS: int = Field(default=4000)
    # Compactador chat: techo de chars de un resultado de tool reinyectado al modelo.
    CHAT_LLM_TOOL_RESULT_MAX_CHARS: int = 16_000

    MCP_TOOL_CACHE_ENABLED: bool = True
    MCP_TOOL_CACHE_TTL_SECONDS: int = 900
    # Conexión SSE al MCP. El read debe ser mayor que MSSQL_QUERY_TIMEOUT (90 s)
    # para que falle primero la query con mensaje claro, no el stream.
    MCP_SSE_CONNECT_TIMEOUT_S: float = 15
    MCP_SSE_READ_TIMEOUT_S: float = 120

    # Post-proceso PII en prosa LLM (conservador; desactivar si hay falsos positivos)
    PII_POST_SANITIZE_ENABLED: bool = Field(
        default=True,
        validation_alias=AliasChoices("PII_POST_SANITIZE_ENABLED", "NPL_PII_POST_SANITIZE_ENABLED"),
    )

    # Motor de ejecución de ciclos (agent_runs)
    # ── Multiempresa y comercialización ─────────────────────────────────────
    # Empresa por defecto (slug) cuando la petición no trae empresa (instalación
    # de una sola empresa, localhost). Vacío = obligatorio subdominio o cabecera.
    CWP_DEFAULT_TENANT: str = "principal"
    # Dominio base de la plataforma online (p. ej. cognitionworkers.com): la empresa
    # es el subdominio (acme.cognitionworkers.com). Vacío = sin subdominios.
    CWP_BASE_DOMAIN: str = ""
    # Subdominios reservados de la plataforma (no son empresas).
    CWP_RESERVED_SUBDOMAINS: str = "www,app,api,admin,panel,static,mail,status,docs"
    # Permitir elegir empresa con la cabecera X-CWP-Tenant (desarrollo, API interna).
    CWP_ALLOW_TENANT_HEADER: bool = True
    # PostgreSQL Row-Level Security como segunda barrera de aislamiento.
    CWP_DB_RLS: bool = True
    # Clave de cifrado de secretos en BD (claves de IA, tokens OAuth). Vacío = JWT_SECRET.
    CWP_SECRETS_KEY: str = ""
    # URL pública de la plataforma raíz (alta, callbacks OAuth, Stripe). P. ej. https://cognitionworkers.com
    PLATFORM_BASE_URL: str = ""
    # Alta pública de empresas desde la web
    PUBLIC_SIGNUP_ENABLED: bool = False
    # Stripe (cobros). Sin STRIPE_SECRET_KEY los planes de pago quedan en «pendiente de pago».
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""
    # Google OAuth de la plataforma (Gmail, Sheets, Docs, Drive por empresa)
    GOOGLE_OAUTH_CLIENT_ID: str = ""
    GOOGLE_OAUTH_CLIENT_SECRET: str = ""
    TIKTOK_CLIENT_KEY: str = ""
    TIKTOK_CLIENT_SECRET: str = ""
    TIKTOK_REDIRECT_URI: str = ""
    # Datos de ContaPlus por empresa (volumen compartido con mcp-contaplus)
    CONTAPLUS_DATA_ROOT: str = "/data/contaplus"

    RUNS_TICKER_ENABLED: bool = True
    RUNS_TICKER_INTERVAL_S: int = 60
    # Tareas programadas: escalonado global para no saturar el LLM local
    SCHEDULED_MAX_INFLIGHT: int = 2
    SCHEDULED_MIN_GAP_S: int = 90
    # Recuperación tras parada (portátil apagado): hueco mínimo entre barridos para
    # considerar que hubo parada, minutos de ventana de drenado y antigüedad máxima
    # de las ejecuciones perdidas que se recuperan.
    SCHEDULED_RECOVERY_GAP_S: int = 600
    SCHEDULED_RECOVERY_DRAIN_MIN: int = 120
    SCHEDULED_RECOVERY_MAX_AGE_D: int = 7

    # Fuentes locales (carpeta del equipo → área «fuentes» del conocimiento):
    # raíz en el contenedor, cadencia del re-barrido y límites por fichero.
    FUENTES_FS_ROOT: str = "/data/empresa/fuentes"
    FUENTES_SYNC_EVERY_S: int = 300
    FUENTES_MAX_FILE_MB: int = 20
    FUENTES_MAX_TEXT_KB: int = 400
    # CWP 5.0 · runtime 24/7: en Docker el ticker vive en el servicio «worker»
    # (python -m app.worker) y el backend web arranca con RUNS_TICKER_ENABLED=false.
    CWP_DEFAULT_MAX_CONCURRENT_AGENTS: int = 3
    CWP_DEFAULT_DAILY_LLM_BUDGET_CENTS: int = 0  # 0 = sin límite
    CWP_WORKER_HEARTBEAT_FILE: str = "/tmp/cwp-worker.heartbeat"
    # CWP10 G5: observabilidad opt-in. Las trazas van al collector local del
    # stack (Tempo); el collector hace fanout OTLP al stack del cliente si existe.
    OTEL_ENABLED: bool = False
    OTEL_EXPORTER_OTLP_ENDPOINT: str = "http://otel-collector:4318"
    OTEL_SERVICE_NAME: str = "cwp-backend"
    # Paquetes .cwpkg: almacén y clave de firma (HMAC-SHA256) de Cognition Workers
    CWP_PACKAGES_STORE: str = "/app/datos/paquetes"
    CWP_PACKAGE_SIGNING_KEY: str = ""
    CWP_PACKAGE_REQUIRE_SIGNATURE: bool = False
    CWP_PACKAGE_MAX_MB: int = 50
    # CWP 3.2: Redis Streams despierta al despachador del bus al momento (sin Redis, lo barre el ticker).
    BUS_REDIS_ENABLED: bool = True
    # Guardarraíles del bus. Tokens de IA por hilo (todas las conversaciones del hilo; 0 = sin límite).
    BUS_THREAD_TOKEN_BUDGET: int = 300_000
    # Devoluciones de una misma pieza (SUB-AAAA-NNNN…) por el mismo revisor antes de retener; 0 = sin tope.
    BUS_MAX_DEVOLUCIONES: int = 2
    BUS_MAX_THREAD_MESSAGES: int = 40
    BUS_MAX_HOPS: int = 8
    # Rondas de LLM por avance antes de escalar sin tool de control.
    # Override por agente: checkpoint_config.max_rounds_per_advance.
    RUNS_MAX_ROUNDS_PER_ADVANCE: int = 20
    RUNS_MAX_ROUNDS_PER_ADVANCE_MIN: int = 3
    RUNS_MAX_ROUNDS_PER_ADVANCE_MAX: int = 50
    # Presupuesto de turnos del ciclo si el agente no fija checkpoint_config.max_turns.
    RUNS_DEFAULT_MAX_TURNS: int = 30
    # El recordatorio de tool de control empieza N rondas antes del tope (0 = solo la última).
    RUNS_CONTROL_REMINDER_ROUNDS_BEFORE_LIMIT: int = 2
    # Ronda extra si en el último turno hubo escritura de producto o solo texto.
    RUNS_CONTROL_TEXT_ONLY_EXTRA_ROUNDS: int = 1
    RUNS_LEASE_SECONDS: int = 120
    RUNS_CONTEXT_PROMPT_MAX_CHARS: int = 6000
    RUNS_STEP_HISTORY_IN_PROMPT: int = 15
    RUNS_LLM_NOTE_MAX_CHARS: int = 8000
    # Compactador ciclo: techo de chars reinyectados al modelo (el JSON completo se guarda).
    CYCLE_TOOL_RESULT_MAX_CHARS: int = 80_000
    # Ventana de revisión del cierre propuesto por el agente: la persona puede
    # confirmarlo o cancelarlo; sin respuesta, el ticker lo cierra al vencer.
    RUNS_CLOSE_GRACE_HOURS: int = 72
    # Token opcional para POST /api/runs/tick desde un cron externo (header X-Tick-Token).
    RUNS_TICK_TOKEN: str = ""

    # Ficheros de ciclos (B1) — Azure Blob Storage (staacwppro) / Azurite en local.
    # auto: azure si hay AZURE_STORAGE_* configurado. En production sin almacén
    # el arranque FALLA (fail-closed): memoria solo en tests/CI.
    RUN_FILES_BACKEND: str = "auto"  # auto | local | azure | memory
    # Despliegue on-prem (ZGX): carpeta raíz del almacén en disco. Con valor y sin
    # Azure Storage configurado, «auto» usa disco local (subcarpetas ciclos/ y knowledge/).
    LOCAL_STORAGE_ROOT: str = ""
    # Vía Managed Identity (pendiente del rol de plano de datos; no se usa aún en PRO).
    AZURE_STORAGE_ACCOUNT_URL: str = ""
    # PRO y local/Azurite: connection string con clave de cuenta, inyectada como
    # secreto de la Container App. Tiene prioridad sobre ACCOUNT_URL.
    AZURE_STORAGE_CONNECTION_STRING: str = ""
    RUN_FILES_CONTAINER: str = "ciclos"
    RUN_FILES_MAX_BYTES: int = 25 * 1024 * 1024

    # Base de conocimiento (grafo de .md + plantillas en Blob Storage).
    # Mismo storage account que los ficheros de ciclos; contenedor propio.
    KNOWLEDGE_BACKEND: str = "auto"  # auto | local | azure | memory
    KNOWLEDGE_CONTAINER: str = "knowledge"
    KNOWLEDGE_MAX_FILE_BYTES: int = 25 * 1024 * 1024
    # Techo de caracteres que una tool de lectura devuelve al modelo por documento.
    KNOWLEDGE_READ_MAX_CHARS: int = 20000

    # Búsqueda semántica del conocimiento (pgvector + embeddings Gemini REST).
    # EMBEDDING_DIMS debe coincidir con la columna de la migración 045; cambiar de
    # modelo exige reindexar (script reindex_embeddings).
    EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIMS: int = 768
    EMBEDDING_BATCH: int = 90
    EMBEDDING_TIMEOUT_S: int = 30
    # Clave explícita para embeddings; vacío = la del proveedor «gemini» del catálogo.
    EMBEDDINGS_API_KEY: str = ""
    # Troceo de los .md del conocimiento para indexar (caracteres, no tokens).
    KNOWLEDGE_CHUNK_CHARS: int = 3200
    KNOWLEDGE_CHUNK_OVERLAP: int = 320
    # Sync de fuentes: embebe lo volcado a .md (False = solo texto, sin vectores).
    FUENTES_EMBED_SYNC: bool = True
    # Sync: con tamaño+mtime sin cambios no se re-hashéa (ahorra I/O en
    # bibliotecas grandes servidas por SMB o en discos del NAS).
    FUENTES_STAT_FASTPATH: bool = True

    # Espejo del wiki LLM hacia una carpeta host (relativa a la carpeta de
    # fuentes del tenant). Vacío = sin exportación. P. ej. «obsidianmacos/wiki»
    # cuando el vault Obsidian está montado en fuentes/<slug>/obsidianmacos.
    FUENTES_WIKI_EXPORT: str = ""

    # API interna «cerebro» (MCP externo del segundo cerebro).
    CEREBRO_TENANT_SLUG: str = ""  # vacío = CWP_DEFAULT_TENANT o la empresa si solo hay una
    CEREBRO_INBOX_PREFIX: str = "inbox/"
    CEREBRO_MAX_WRITE_KB: int = 200
    # Retención por tipo (días desde el cierre del ciclo). PENDIENTE DE VALIDAR (P-15).
    RUN_FILES_RETENTION_DAYS_EVIDENCIA: int = 730
    RUN_FILES_RETENTION_DAYS_PRODUCTO: int = 730
    RUN_FILES_RETENTION_DAYS_APORTACION: int = 365

    # CWP Spider · Descubrimiento y Transformación
    SPIDER_ENABLED: bool = True
    # Cada cuánto el ticker sincroniza las fuentes de una campaña activa (segundos).
    SPIDER_SYNC_INTERVAL_S: int = 900
    # Raíz de los file systems montados en solo lectura para las fuentes `fs`.
    SPIDER_FS_ROOT: str = "/data/spider"
    # Escalón 3 del clasificador: LLM (local o en la nube, según LLM_PROVIDER) para los ambiguos.
    SPIDER_LLM_CLASSIFY: bool = True
    SPIDER_LLM_BATCH: int = 20
    # Máximo de elementos por lote de sincronización (protege el hilo del ticker).
    SPIDER_SYNC_MAX_ITEMS: int = 5000
    # Agregación mínima: ninguna métrica por puesto con menos actores distintos.
    SPIDER_MIN_ACTORS: int = 5
    # Graph y Jira: tiempo máximo por petición HTTP.
    SPIDER_HTTP_TIMEOUT_S: float = 30

    @property
    def llm_provider(self) -> str:
        value = (self.LLM_PROVIDER or "").strip().lower()
        return value if value in LLM_PROVIDERS else "ollama"

    @property
    def llm_is_azure(self) -> bool:
        return self.llm_provider == "azure"

    @property
    def llm_default_model(self) -> str:
        return (self.AZURE_OPENAI_DEPLOYMENT or "").strip()

    @property
    def llm_is_cloud(self) -> bool:
        return self.llm_provider == "cloud"

    @property
    def cloud_api_keys(self) -> dict[str, str]:
        """Proveedores en la nube con clave en el entorno (slug → clave)."""
        keys = {"gemini": self.GEMINI_API_KEY, "qwen": self.QWEN_API_KEY, "openrouter": self.OPENROUTER_API_KEY}
        return {k: v.strip() for k, v in keys.items() if (v or "").strip()}

    @property
    def llm_configured(self) -> bool:
        if self.llm_is_cloud:
            return bool(self.cloud_api_keys and (self.LLM_DEFAULT_REF or "").strip())
        if self.llm_is_azure:
            return bool(self.AZURE_OPENAI_ENDPOINT.strip() and self.AZURE_OPENAI_DEPLOYMENT.strip())
        return bool(self.LLM_BASE_URL.strip() and self.llm_default_model)

    @property
    def azure_llm_configured(self) -> bool:
        """Nombre histórico: «hay LLM configurado», sea cual sea el proveedor."""
        return self.llm_configured

    @property
    def frontend_base_url(self) -> str:
        if self.FRONTEND_BASE_URL.strip():
            return self.FRONTEND_BASE_URL.strip().rstrip("/")
        origins = self.allowed_origins_list
        return origins[0].rstrip("/") if origins else ""

    @property
    def microsoft_redirect_uri(self) -> str:
        if self.MICROSOFT_REDIRECT_URI.strip():
            return self.MICROSOFT_REDIRECT_URI.strip()
        base = self.PUBLIC_BACKEND_BASE_URL.strip().rstrip("/")
        if base:
            return f"{base}/oauth/callback"
        return ""

    @property
    def microsoft_oauth_configured(self) -> bool:
        required = (
            self.MICROSOFT_CLIENT_ID,
            self.MICROSOFT_CLIENT_SECRET,
            self.MICROSOFT_TENANT_ID,
            self.microsoft_redirect_uri,
        )
        return self.MICROSOFT_OAUTH_ENABLED and all(value and value.strip() for value in required)

    @field_validator("JWT_SECRET")
    @classmethod
    def validate_jwt_secret(cls, v: str) -> str:
        if not v or len(v) < 32:
            raise ValueError("JWT_SECRET debe tener al menos 32 caracteres")
        return v

    @model_validator(mode="after")
    def sync_llm_model(self) -> "Settings":
        """Con proveedor local, LLM_MODEL es el modelo por defecto de plataforma.

        El resto del código (trazas, tarifas, ficha del agente) lee
        AZURE_OPENAI_DEPLOYMENT como «modelo por defecto»: se rellena aquí para no
        tocar cada consumidor.
        """
        if self.llm_is_cloud:
            if (self.LLM_DEFAULT_REF or "").strip():
                self.AZURE_OPENAI_DEPLOYMENT = self.LLM_DEFAULT_REF.strip()
            return self
        if self.llm_provider != "azure" and (self.LLM_MODEL or "").strip():
            self.AZURE_OPENAI_DEPLOYMENT = self.LLM_MODEL.strip()
        return self

    @model_validator(mode="after")
    def forbid_dev_defaults_in_production(self) -> "Settings":
        if self.ENVIRONMENT != "production":
            return self
        if self.JWT_SECRET == _DEFAULT_DEV_JWT_SECRET:
            raise ValueError("En producción JWT_SECRET debe definirse explícitamente")
        if self.DATABASE_URL == _DEFAULT_LOCAL_DATABASE_URL:
            raise ValueError("En producción DATABASE_URL debe definirse explícitamente")
        return self

    @property
    def allowed_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"
        populate_by_name = True


settings = Settings()


def get_error_message(detail: str, production_message: str = "Error interno del servidor") -> str:
    if settings.ENVIRONMENT == "production":
        return production_message
    return detail
