# CWP · Cognition Workers Platform · 5.0

## CWP 5.0 · [[multiempresa]] y multidepartamento

- **Empresas aisladas** (solo comparten el catálogo de conectores MCP) y **departamentos** que solo
  comparten el conocimiento general de la empresa. Solo el superadmin cambia de empresa y departamento.
- **Agentes 24/7** en el servicio `worker` (programadas, colas continuas, eventos MCP, mensajería),
  con cuotas por empresa.
- **Empresas virtuales en un solo archivo** (`.cwpkg`): vista previa, merge versionado y reversión.
- Logo por empresa y color/rótulo por departamento.
- La marca vuelve a ser **CWP** (la 4.0 se presentaba como «Kiril»): `deploy/cwp_rebrand.py` para el
  código y la migración `028_marca_cwp` + `backend/scripts/marca_cwp.py` para los datos ya guardados.
- Guía completa: [`docs/cwp-5.0.md`](docs/cwp-5.0.md). Arranque en el Mac: `lanzar-cwp-5.0.command`;
  despliegue en el NAS: `desplegar-nas.command`.

Plataforma on-prem para diseñar, gobernar y operar **Digital Workers**: agentes de IA con misión, reglas, skills, conocimiento y permisos explícitos, que trabajan en ciclos trazables y piden datos o aprobación a las personas cuando lo necesitan.

Dos formas de desplegarla:

- **ZGX (on-prem)**: todo en local (NVIDIA GB10 · ARM64): PostgreSQL, Redis, API, consola, conectores MCP y el LLM vía Ollama. Nada sale de tu infraestructura.
- **Mac + IA en la nube (3.1)**: CWP en Docker en el Mac y modelos baratos en la nube (Gemini Flash-Lite o Qwen Flash), sin Ollama ni GPU. Ver [`docs/mac-nube.md`](docs/mac-nube.md).

## CWP 3.2 · mensajería entre agentes y nuevo Mi inbox

- **Bus de mensajes entre agentes, supervisado**: los agentes se dejan instrucciones, preguntas y
  avisos (directos o en canales a los que escuchan otros agentes). Cada mensaje es un documento JSONB en
  PostgreSQL (con RLS y auditoría) y Redis Streams despierta al agente destinatario al momento.
  Las personas lo ven todo en **Supervisión → Mensajería** y pueden aprobar, retener, editar, cancelar
  o reintentar mensajes, pausar canales o exigir aprobación. Guardarraíles contra bucles y gasto.
- **Mi inbox** ahora es un **panel de agentes** (qué corre, qué te espera, quién está libre) más una
  **bandeja** con lo que los agentes le dicen a la persona: avisos, problemas, dudas (se responden
  desde ahí), fallos y trabajo terminado.

Guía: [`docs/mensajeria.md`](docs/mensajeria.md). Migración `025_mensajeria` (se aplica sola al arrancar).

## Subacuático · empresa híbrida de medios con afiliación

Paquete `paquetes/subacuatico-afiliados`: 7 puestos humanos, 12 digital workers que ejecutan el proceso de
publicación (ideas → planificación → afiliación → redacción → vídeo → revisión → publicación → analítica),
7 canales del bus y 8 conectores MCP nuevos (WordPress, YouTube, Instagram, TikTok, GA4/Search Console,
afiliados, estudio de medios con Gemini/Veo/ffmpeg e investigación). Guía: [`docs/subacuatico.md`](docs/subacuatico.md).

```bash
./cwp-mac.sh cargar paquetes/subacuatico-afiliados
./cwp-mac.sh subacuatico-estado
```

## CWP 3.0 Spider · descubrimiento de procesos reales

La araña lee correo y SharePoint de Microsoft 365, Jira, carpetas de red y Gmail (**solo metadatos y
seudónimos** por defecto), reconstruye cómo se trabaja de verdad, lo compara con el proceso oficial y propone
intervenciones (abandonar, rediseñar, automatizar o delegar en un digital worker) que una persona aprueba
puerta a puerta: propuesta → aprobada → replay → sombra → HITL → HOTL → medida.

```bash
./cwp.sh pruebas       # pila de pruebas (proyecto cwp30: :5181 consola, :8005 API) con campaña de demostración
./cwp.sh test-spider   # tests de Spider
```

Consola: **Transformación → Descubrimiento / Propuestas**. Guía completa: [`docs/spider.md`](docs/spider.md).
Diseño: [`docs/descubrimiento-transformacion.md`](docs/descubrimiento-transformacion.md).

## Arquitectura

```
Consola (React · nginx :5179) ──/api──▶ API FastAPI (:8003)
                                         ├─ Motor de chat   (inbox, function calling)
                                         ├─ Motor de ciclos (runs persistentes: pedir datos, aprobaciones, esperas, cierre)
                                         ├─ PostgreSQL 16 · Redis
                                         ├─ Almacén en disco (/data/cwp: ciclos/ y knowledge/)
                                         ├─ MCP (SSE) ──▶ mcp-utils (Excel + ficheros) · otros conectores
                                         └─ LLM ──▶ Ollama (OpenAI-compatible, host:11434/v1)
```

| Carpeta | Qué es |
|---------|--------|
| `backend/` | API FastAPI, modelos, motores de chat y ciclos, gobierno MCP, RBAC, auditoría |
| `frontend/` | Consola React + MUI (línea visual «Instrumento», ver `frontend/src/theme/README.md`) |
| `mcp-servers/` | Conectores MCP propios: `utils`, `gmail`, `sheets`, `docs`, `contaplus`, `m365`, `jira` (Spider) y los de Subacuático (`wordpress`, `youtube`, `meta`, `tiktok`, `analitica`, `afiliados`, `media`, `investigacion`) |
| `paquetes/` | Paquetes de organización (kits de carga) |
| `datos/` | Credenciales de Google y datos de ContaPlus montados en los MCP (no se versiona) |
| `docker-compose.yml` | Stack completo en modo servicio |
| `docker-compose.dev.yml` | Recarga en caliente para desarrollo |
| `cwp.sh` | Arranque, parada, logs y comprobaciones |

## Arranque en el ZGX

Requisitos: Docker + Compose v2 y el Ollama del stack con:

- `OLLAMA_HOST=0.0.0.0:11434` (los contenedores lo alcanzan por `host.docker.internal`).
- `OLLAMA_CONTEXT_LENGTH=32768` o más (los prompts de ciclo superan el contexto por defecto).
- El modelo descargado: `ollama pull gpt-oss:120b` (o el que pongas en `LLM_MODEL`).

```bash
./cwp.sh up        # crea .env si no existe, comprueba Ollama, construye y arranca
./cwp.sh status    # contenedores, API y modelo
./cwp.sh logs      # logs del backend
```

| Servicio | URL |
|----------|-----|
| Consola | http://127.0.0.1:5179 |
| API · salud | http://127.0.0.1:8003/health |
| API · OpenAPI | http://127.0.0.1:8003/docs |

Acceso inicial: `admin@cognitionworkers.com` / `CwpAdmin2026#` (configurable con `CWP_ADMIN_EMAIL` y `CWP_ADMIN_PASSWORD`; cámbiala tras el primer acceso).

Para abrir la consola desde otra máquina (Tailscale, Cloudflare Tunnel) añade su URL a `ALLOWED_ORIGINS` y `FRONTEND_BASE_URL` en `.env` y reinicia (`./cwp.sh up`).

## Multiempresa en el ZGX (1.5)

Una instalación aloja varias **empresas** aisladas (usuarios, agentes, conocimiento, conectores, consumo de IA), con aislamiento en el ORM y Row-Level Security en PostgreSQL. Diseño: `docs/multiempresa.md`; versión online con dominio, HTTPS y cobros: `docs/plataforma-saas.md`.

- Cada empresa entra por su subdominio de `CWP_BASE_DOMAIN`: `http://fincas.localhost:5179` desde el propio ZGX. Para la red local o Tailscale usa `CWP_BASE_DOMAIN=<ip>.sslip.io:5179` (y el mismo valor con `http://` en `PLATFORM_BASE_URL`).
- `http://127.0.0.1:5179` (o la IP) abre la empresa por defecto, `principal`, que conserva los datos de la instalación anterior.
- El superadmin es el **operador**: menú *Plataforma* (empresas, planes, proveedores de IA, plantillas de sector desde `paquetes/`).
- Sin Stripe ni Google todo funciona: el operador da de alta empresas y asigna plan a mano.

Actualizar desde una instalación anterior (no se modifica):

```bash
./cwp.sh migrar ../CWP     # copia BD y ficheros; al arrancar se aplican 021–023 (multiempresa, programadas, expedientes)
```

## Arranque en macOS con IA en la nube (3.1)

CWP en Docker y los modelos en la nube: **no hace falta Ollama ni un Mac con mucha RAM** (MacBook Air vale).
Requisitos: Docker Desktop (u OrbStack) arrancado y una clave de **Gemini** (aistudio.google.com/apikey) o de
**Qwen** (Alibaba Cloud Model Studio, región Singapur). Guía completa: [`docs/mac-nube.md`](docs/mac-nube.md).

```bash
git clone -b cwp-3.1-spider https://github.com/igreal/CWP.git CWP_3.1 && cd CWP_3.1
./cwp-mac.sh up                      # la primera vez pide la clave; abre http://127.0.0.1:5179
./cwp-mac.sh clave qwen              # añade la segunda clave (reserva automática ante 429/5xx)
./cwp-mac.sh ia                      # proveedores, modelos, precios y prueba de conexión
./cwp-mac.sh modelo gemini:gemini-3.8-flash   # cambiar el modelo por defecto
./cwp-mac.sh test-spider             # tests de Spider y del conector en la nube
./cwp-mac.sh down                    # parar (los datos se conservan)
```

| Modelo | USD / 1M tokens (entrada / salida) | Uso |
|---|---|---|
| `gemini:gemini-3.1-flash-lite` | 0,25 / 1,50 | **Por defecto**: buen uso de herramientas, razonamiento acotado a `low` |
| `qwen:qwen3.8-flash` | 0,15 / 0,47 | Reserva por defecto; el más barato con contexto largo |
| `qwen:qwen3.7-flash` | 0,03 / 0,13 | Peticiones ≤32K tokens (clasificador de Spider) |
| `gemini:gemini-3.8-flash` | 0,75 / 3,75 | Agentes exigentes |

- `docker-compose.mac.yml` fuerza `LLM_PROVIDER=cloud`: al arrancar se dan de alta los proveedores con clave, el modelo por defecto pasa a ser `LLM_DEFAULT_REF` y el proveedor local se desactiva.
- Cada agente puede fijar otro modelo en su ficha (`proveedor:modelo`); el coste se registra por agente y modelo.
- Un `.env.mac` de la versión con Ollama se convierte solo a la nube en el primer `up`.

**Cargar el despacho de administración de fincas** (sustituye la organización actual; ver `paquetes/fincas/README.md`)

```bash
./cwp-mac.sh contaplus-demo            # contabilidad de demostración en datos/contaplus
./cwp-mac.sh cargar paquetes/fincas    # copia de seguridad + sustitución
./cwp-mac.sh google-autorizar          # Gmail, Sheets, Docs y Drive (datos/google/credentials.json)
./cwp-mac.sh google-preparar --demo    # registro maestro, carpetas y plantillas en Drive
```

**Llevar la organización del ZGX al Mac**

```bash
# ZGX
./cwp.sh export                                   # backups/cwp-export-AAAAMMDD-HHMMSS.tgz
# Mac (copia el .tgz a la carpeta de CWP)
./cwp-mac.sh import cwp-export-AAAAMMDD-HHMMSS.tgz
```

Sustituye base de datos y ficheros (agentes, organigrama, procesos, conocimiento, ciclos). Los usuarios y contraseñas pasan a ser los del ZGX. Los agentes que tenían `local:gpt-oss:120b` pasan al modelo por defecto en la nube.

## Primeros pasos

1. **Ajustes → Probar LLM**: confirma proveedor, modelo y respuesta.
2. **Mi inbox → Ciclo de ensayo → Lanzar ciclo**: agente de prueba del motor (pide un dato, pide una aprobación y cierra). Es la mejor forma de validar que el modelo usa bien las herramientas de control.
3. **Conectores MCP**: `utils` aparece registrado; clasifica sus tools (lectura / escritura interna / efecto externo) antes de concederlas.
4. **Agentes → Nuevo agente**: misión, reglas, skills, conocimiento, permisos MCP y aprobadores.

## Organización híbrida y procesos

Dos pantallas en **Organización** convierten CWP en el mapa de la empresa de digital workers (metodología CWM):

- **Organigrama**: unidades, puestos con su job description (misión, descripción, responsabilidades, competencias, indicadores, sistemas), personas y los digital workers de los que cada persona es responsable o que usa. Vistas de jerarquía, unidades con su gap, digital workers (a quién pertenecen y qué cubren) y alertas.
- **Procesos**: carriles (personas, digital workers, sistemas, externos) y pasos (tareas, acciones de sistema, decisiones, esperas, aprobaciones). El diagrama de carriles se genera solo a partir de la lista de pasos.

Cada responsabilidad y cada paso lleva decisión **DARA** (delegar, automatizar, rediseñar, abandonar, mantener) y autonomía **hoy → objetivo** (0 manual · 1 asistido · 2 sombra · 3 HITL · 4 HOTL · 5 HOOTL). Con eso CWP calcula:

- Avance hacia el objetivo IA, gap en niveles y unidades de trabajo con gap, por puesto, unidad, proceso y total.
- **Digital workers por construir**: trabajo delegado con objetivo ≥ sombra sin agente asignado.
- Alertas CWM: digital worker sin responsable humano (regla 1), aprobaciones en carril de agente, puestos vacantes, procesos sin dueño y la regla de honestidad DARA (menos del 10 % a rediseñar o abandonar).

Datos de ejemplo: una gestoría para autónomos y pymes (`CWP_SEED_ORG_DEMO=1`). Solo se siembra si no hay organigrama; pon `0` cuando cargues el tuyo. Permisos: `VIEW/EDIT_PAGE_ORGANIGRAMA` y `VIEW/EDIT_PAGE_PROCESOS` (operador y auditor ven; admin edita).

## Gobierno

- Cada tool MCP se clasifica: `read`, `write` (escritura interna), `external` (efecto fuera de CWP), `legacy` o sin clasificar. Lo no clasificado no se ofrece ni se ejecuta.
- `write` y `external` se conceden tool a tool; en modo prueba las `external` no se ejecutan.
- Acceso por rol y por usuario a cada agente; auditoría de conversaciones y ciclos; coste y tokens por agente y modelo.

## LLM

| Proveedor | Variables |
|-----------|-----------|
| `ollama` (por defecto) | `LLM_BASE_URL`, `LLM_MODEL` |
| `openai` (vLLM, LM Studio…) | `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` |
| `azure` | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT` |
| `cloud` (3.1) | `GEMINI_API_KEY`, `QWEN_API_KEY`, `OPENROUTER_API_KEY`, `LLM_DEFAULT_REF`, `LLM_FALLBACK_REF` |

Cada agente puede fijar su propio modelo en su ficha; el selector lista los modelos de los proveedores activos (con `ollama`, los que expone Ollama). Con `OLLAMA_MAX_LOADED_MODELS=1`, conviene que todos usen el mismo para evitar recargas.

## Conectores MCP

Ver [`mcp-servers/README.md`](mcp-servers/README.md). Un conector nuevo = un servidor `FastMCP` en `mcp-servers/servers/`, su servicio en `docker-compose.yml` y su registro (consola → Conectores MCP, o `LOCAL_MCP` en `backend/scripts/sync_mcp_local.py`).

## Desarrollo y tests

```bash
./cwp.sh dev                                   # API con --reload y consola Vite
./cwp.sh test                                  # tests del backend (PostgreSQL real)
cd frontend && npm install && npm test         # tests de la consola
cd mcp-servers && python -m pytest tests -q    # tests del MCP utils
```

## Datos

Volúmenes Docker: `postgres_data` (base de datos), `cwp_files` (ficheros de ciclos y conocimiento), `mcp_utils_data` (sandbox del MCP), `redis_data`. `./cwp.sh down` conserva los datos; `docker compose down -v` los borra.

## Notas relacionadas
- [[SECURITY_MODEL]]
- [[cwp-5.0]]
- [[mac-nube]]
- [[plataforma-saas]]
