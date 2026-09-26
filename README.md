# Kiril · Plataforma de agentes (desarrollo local)

## Despliegue on-prem (ZGX · ARM64) — PostgreSQL + Ollama

Desde esta versión el stack local no depende de Azure ni de imágenes amd64:

| Pieza | Antes (Azure) | Ahora (local) |
|---|---|---|
| Base de datos | SQL Server 2022 (amd64) | **PostgreSQL 16** (`postgres:16-alpine`) |
| LLM | Azure OpenAI / AI Foundry | **Ollama** local vía API OpenAI-compatible (`LLM_PROVIDER=ollama`) |
| Ficheros de ciclos y conocimiento | Azure Blob / Azurite | **Disco local** (`LOCAL_STORAGE_ROOT`, volumen `kiril_files`) |
| Driver | ODBC 18 (repo Microsoft amd64) | `psycopg` (wheel ARM64) |

Azure sigue soportado: `LLM_PROVIDER=azure` + variables `AZURE_OPENAI_*`, y `DATABASE_URL=mssql+pyodbc://…` (requiere reinstalar `pyodbc` y el driver ODBC).

### Requisitos en el lado de Ollama

El servicio Ollama (en `~/stack-llm`) debe:

- Escuchar en `0.0.0.0:11434` (o compartir red Docker con Kiril y usar `LLM_BASE_URL=http://ollama:11434/v1`).
- Tener el modelo descargado: `ollama pull gpt-oss:120b` (o el que fijes en `LLM_MODEL`).
- **Contexto ampliado**: `OLLAMA_CONTEXT_LENGTH=32768` o más. El prompt de un ciclo con resultados de tools supera el contexto por defecto y Ollama lo truncaría en silencio.
- `OLLAMA_NUM_PARALLEL=2` si varios usuarios/agentes van a usarlo a la vez. Con `OLLAMA_MAX_LOADED_MODELS=1`, conviene que todos los agentes usen el mismo modelo.

### Arranque

```bash
cd kiril
cp .env.example .env        # revisa LLM_MODEL y JWT_SECRET
docker compose up --build -d
docker compose logs -f backend
```

Comprobación: consola http://127.0.0.1:5179 → **Ajustes** → «Probar LLM» (o `POST /api/platform/llm/ping`).
El selector de modelo de cada agente lista los modelos que expone Ollama (`GET /v1/models`).

Semillas por defecto en local: usuario `kiril@aliseda.com` y el agente de ensayo `ciclo_ensayo` (motor de ciclos, sin MCP).
Mario y los MCP de Aliseda quedan desactivados (`KIRIL_SEED_CONSULTA_ACTIVOS=0`, `KIRIL_SYNC_*=0`) porque dependen de las BBDD SQL Server del cliente.

> Si venías de un volumen de SQL Server, no hay migración de datos: el esquema se crea limpio en PostgreSQL con `alembic upgrade head`.

---

Stack local con Docker: **SQL Server 2022** + Redis + API + consola. El motor de datos es el mismo que en PRO (Azure SQL). Azure AI Foundry solo para el LLM en cloud.

Docker Desktop necesita **≥ 4 GB de RAM** (SQL Server pide ~2 GB). El primer arranque del motor puede tardar 30–60 s.

## Arranque

```bash
cd kiril
cp .env.example .env
docker compose up --build
```

Si venías de un volumen anterior, recrea datos con `docker compose down -v` — el historial Alembic es una baseline única.

| Servicio   | URL |
|-----------|-----|
| Consola   | http://127.0.0.1:5179 |
| API       | http://127.0.0.1:8008/health (puerto en `.env`: `BACKEND_PORT`) |
| OpenAPI   | http://127.0.0.1:8008/docs |

## Usuario inicial (tras seed automático)

| Email | Rol | Contraseña |
|-------|-----|------------|
| kiril@aliseda.com | Super Admin | K1r1lAl1s3da2026# |

El resto de usuarios se crean desde la plataforma. En **producción** no se siembra salvo `KIRIL_SEED_DEMO_USERS=1`.

## Primer admin (instalación vacía)

```bash
curl http://127.0.0.1:8003/api/auth/setup-token
# Registrar con POST /api/auth/create-first-admin + header X-Setup-Token
```

## Estructura

```
kiril/
├── docker-compose.yml
├── backend/          FastAPI + SQL Server + Redis + RBAC
└── frontend/         React + MUI (consola Kiril)
```

## Fase actual (v0.3)

Plataforma de agentes con **Mario** (consulta de activos · Azure OpenAI + tools MCP), UI **híbrida** (prosa + tarjetas), cache Redis de consultas MCP y consola de configuración.

### MCP Aliseda (servidores externos)

Cuatro servidores MCP en [`../mcp-servers/`](../mcp-servers/README.md) (SSE · puertos 8101–8104). Kiril los registra con `scripts/sync_mcp_local.py`.

En `kiril/.env`:

```env
MCP_LIVE_ENABLED=true
MCP_DEFAULT_HOST=host.docker.internal
CHAT_LLM_ENABLED=true
MCP_TOOL_CACHE_ENABLED=true
MCP_TOOL_CACHE_TTL_SECONDS=900
```

Con `MCP_LIVE_ENABLED=true`, el inbox invoca tools reales contra SQL Server. Con `false`, Mario responde con LLM pero **sin datos MCP**.

Con `CHAT_LLM_ENABLED=true` y `AZURE_OPENAI_API_KEY`, el inbox usa **function calling**: el modelo elige tools y redacta en español. Las tarjetas visuales las genera `response_composer` (no el LLM).

### Demo conversacional

1. Rellena `AZURE_OPENAI_API_KEY` en `kiril/.env`.
2. Activa MCP live y LLM (ver arriba).
3. Levanta `mcp-servers` (8101–8104).
4. Entra como `kiril@aliseda.com` → **Mi inbox** → chat **Mario**.
5. Activo de prueba: `VI-007-006-001-00C`.

| Pantalla | Estado |
|----------|--------|
| Mi inbox | Chat LLM + MCP + UI híbrida |
| Centro de mando | KPIs reales |
| Agentes | Registro + wizard (misión, reglas, **presentación**, MCP) |
| Capacidades | skills del catálogo |
| Conectores MCP | 4 servidores + **16 tools** |
| Conocimiento | 5 documentos |
| Ajustes | Flags runtime + ping LLM |
| Auditoría | Eventos de conversación |

- **Operador**: Mi inbox
- **Auditor**: Centro de mando + Auditoría
- **Admin / Super Admin**: todas las pantallas + gestión usuarios/roles

## Azure OpenAI / AI Foundry

El stack local corre en Docker; las llamadas al LLM van al recurso Azure OpenAI del tenant. No commitear la API key: solo en `kiril/.env` (gitignored).

### Autenticación según entorno

| Entorno | Método | Variables |
| --- | --- | --- |
| **Docker local** | API key (Key1 del portal) | `AZURE_OPENAI_API_KEY` |
| **Backend en host** | `az login` → DefaultAzureCredential | endpoint + deployment (sin key) |
| **Azure** | UAMI + RBAC | `AZURE_OPENAI_UAMI_CLIENT_ID` |

## Microsoft Entra ID

El login corporativo usa la app `OAUTHKIRIL` (tenant Aliseda). El client secret no va en el repo: se inyecta desde `KV-KIRIL-PRO` (`secret-oauth`).

Redirect URI de producción: `https://be-kiril.anticipa.com/oauth/callback`. En local, registrar también `http://127.0.0.1:8003/oauth/callback` y poner `MICROSOFT_OAUTH_ENABLED=true` más el secret en `kiril/.env`.

Rol necesario: **Cognitive Services OpenAI User** (o Azure AI User) sobre el recurso Foundry.

### Configurar `.env` (Docker)

```env
AZURE_OPENAI_ENDPOINT=https://<recurso>.cognitiveservices.azure.com/
AZURE_OPENAI_API_KEY=<Key1 del portal Foundry>
AZURE_OPENAI_DEPLOYMENT=gpt-4.1-mini
AZURE_OPENAI_API_VERSION=2024-10-21
```

Alternativa sin key: `az login` y ejecutar el backend **fuera de Docker** — el SDK usará `DefaultAzureCredential`. En Azure se recomienda Managed Identity.

### Probar conexión

Tras `docker compose up -d` y rellenar `.env`:

```bash
docker compose restart backend
docker compose exec backend python scripts/test_foundry_connection.py
```

O como admin en la API (requiere sesión):

- `GET /api/platform/llm/status`
- `POST /api/platform/llm/ping`

Kiril usa Azure OpenAI en el inbox cuando `CHAT_LLM_ENABLED=true`. En pruebas, no enviar PII real hasta validar el enmascarado.

## Tests backend

Los tests (local y CI) corren contra SQL Server.

```bash
docker compose exec backend pytest tests/ -q
docker compose exec backend python scripts/test_mcp_all.py
```

CI/CD: Azure DevOps (`dev.azure.com/aliseda/KIRIL`). Pipelines en [`.azure-pipelines/`](../.azure-pipelines/README.md) (`ci.yml` en PR; `deploy-app-prod.yml` al push a `main` hacia `RG-KIRIL-PRO`). Auth en PRO sigue siendo JWT hasta cablear Entra ID.
