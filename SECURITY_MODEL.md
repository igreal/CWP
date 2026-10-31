# Modelo de seguridad · CWP 8.0

Modelo de amenazas de CWP (Cognition Workers Platform) en la rama 8.0. Lo usan los escaneos de seguridad para priorizar hallazgos; mantenlo al día cuando cambie la arquitectura. Las líneas marcadas *(suposición)* no están confirmadas por el propietario.

## 1. Visión general y modos de despliegue

CWP crea, gobierna y ejecuta *digital workers* (agentes LLM). Dos modos con el mismo código:

- **Una empresa (on-prem: ZGX, Mac, NAS)** — `docker-compose.yml` (+ `.mac`, `.nas`, `.local`). Sin `CWP_BASE_DOMAIN`: toda petición cae en la empresa `CWP_DEFAULT_TENANT` (`principal`). Publica `frontend` (5179), `backend` (8003) y `web` (8080) en todas las interfaces; `postgres` y `redis` solo en loopback.
- **Plataforma multiempresa (SaaS)** — `docker-compose.yml` + `docker-compose.saas.yml`. Caddy (`deploy/Caddyfile`) termina TLS por subdominio (`on_demand_tls` validado por `/api/public/tls-ask`) y es lo único publicado (80/443); backend en `ENVIRONMENT=production`, `CWP_ALLOW_TENANT_HEADER=false`, `CWP_SECRETS_KEY` obligatorio, alta pública (`PUBLIC_SIGNUP_ENABLED`) y cobros Stripe. Guía: `docs/plataforma-saas.md`, diseño: `docs/multiempresa.md`.

Servicios: `frontend` (nginx + consola React/PWA), `backend` (FastAPI), `worker` (runtime 24/7 de agentes), servidores MCP (`mcp-servers/servers/*`, `mcp-servers/ic/`), `web` (nginx que sirve el sitio web publicado por los agentes), `postgres`, `redis`, LLM (Ollama local o proveedores remotos vía `services/llm/llm_router.py`).

## 2. Fronteras de confianza

1. Internet / red local ↔ Caddy o nginx ↔ backend.
2. **Empresa ↔ empresa** (SaaS): aislamiento por `tenant_id` en ORM + RLS de PostgreSQL + prefijo de almacenamiento.
3. Operador de la plataforma (`/api/superadmin`) ↔ administradores de empresa ↔ usuarios.
4. Backend ↔ LLM: la salida del modelo no es confiable (decide llamadas a herramientas).
5. Backend ↔ servidores MCP y APIs externas (Google, Odoo, WordPress, Meta, TikTok, YouTube, Jira, M365, Devin, IMAP/SMTP).
6. Contenido externo (ficheros, correos, documentos, Excel, resultados MCP, paquetes `.cwpkg`, fuentes de descubrimiento) ↔ prompt de los agentes.
7. Servicios internos (`/api/internal/*`, MCP) ↔ resto de la red Docker.
8. Contenedores ↔ host.

## 3. Componentes

| Componente | Código |
|---|---|
| **Consola web** | `frontend/` (incluye Sonny y PWA) |
| **Autenticación y permisos** | `backend/app/api/auth.py`, `admin.py`, `access.py`, `setup.py`, `core/security.py`, `core/dependencies.py`, `core/*permissions*.py`, `core/redis_auth.py`, `services/microsoft_oauth.py` |
| **Multiempresa y plataforma** | `core/tenancy.py`, `core/crypto.py`, `api/public.py`, `api/superadmin.py`, `api/tenant_admin.py`, `api/packages.py`, `services/tenant_service.py`, `services/billing_service.py`, `alembic/` (RLS) |
| **API de negocio** | resto de `backend/app/api/` (plataforma, conocimiento, inbox, bandeja, expedientes, mensajería, departamentos, documentos, programadas, descubrimiento, generador, org, runs) |
| **Motor de agentes** | `services/agent_run_engine.py`, `agent_chat_engine.py`, `agent_bus.py`, `scheduled_tasks.py`, `cycle_briefing.py`, `mcp_client.py`, `integration_service.py`, `untrusted_input.py`, `pii_*`, `services/llm/`, `services/discovery/` |
| **Servicios internos** | `api/web_internal.py`, `api/workspace_db.py`, `documents.internal` (`/api/internal/*`) |
| **Conectores MCP** | `mcp-servers/` (utils, integraciones externas, `shared/tenant_ctx.py`, `ic/`) |
| **Paquetes** | `services/cwpkg/`, `services/org_package_loader.py`, `paquetes/`, `generador/`, `deploy/construir_cwpkg.py` |
| **Despliegue** | `docker-compose*.yml`, `deploy/`, `cwp*.sh`, `*.command`, Dockerfiles, `.env*.example`, `website/` |

## 4. Puntos de entrada

- **Sin autenticar**: `/api/auth/login|refresh|recuperar-password|restablecer-password`, `/api/auth/setup-token` + `create-first-admin` (solo sin admin), `/api/setup` (onboarding), `/api/public/*` (alta de empresa, planes, `tls-ask`, webhook Stripe firmado, callback OAuth de Google), `/health*`, `/docs` fuera de production, sitio web `web`.
- **Autenticados**: JWT HS256 con `tid` de empresa (cookie por subdominio o Bearer), CSRF por cabecera en rutas mutadoras; roles de empresa (`super_admin`, `admin`, `operador`, `auditor`) y operador de plataforma (`require_platform_operator`).
- **Internos**: `/api/internal/web|db|documentos` con cabecera `X-CWP-Internal` = `CWP_INTERNAL_TOKEN` (valor por defecto `cwp-internal` en `docker-compose.yml`; **si está vacío no hay comprobación**). Operan en `system_scope()` con la empresa que indica el llamante. Son alcanzables por el puerto público del backend y por el proxy `/api/` de nginx.
- **Ficheros**: subidas a ciclos, conocimiento, documentos y paquetes (Caddy `max_size 210MB`).
- **Indirectos**: todo texto que llega al LLM y las herramientas que este decide llamar (MCP, `db_*`, publicación web, correo, redes sociales).

## 5. Activos

- **Datos de cada empresa** (PII, documentos, expedientes, Workspace DB, conocimiento): su fuga a otra empresa es el peor caso en SaaS.
- **Secretos por empresa** cifrados con Fernet (`core/crypto.py`): claves de IA, tokens OAuth de Google/Meta/TikTok, credenciales Odoo/IMAP/Devin; y los secretos de plataforma (`JWT_SECRET`, `CWP_SECRETS_KEY`, `CWP_PACKAGE_SIGNING_KEY`, Stripe).
- **Integridad de las acciones externas** de los agentes: correos enviados, publicaciones en web/redes, escrituras en ERP/contabilidad.
- **Cuentas y sesiones**; control de la plataforma (operador) y de cada empresa (super_admin).
- **Facturación y cuotas** (planes, presupuestos de LLM).
- **El host** (Docker, volúmenes, Ollama).

## 6. Atacantes *(suposición: todos importan)*

1. **Visitante anónimo de Internet** (SaaS): alta pública, endpoints públicos, toma de subdominios, webhooks.
2. **Empresa cliente maliciosa** (SaaS, alta gratuita): intenta leer o escribir datos o secretos de otra empresa, o consumir recursos/LLM ajenos.
3. **Usuario de bajo rol** dentro de una empresa (operador/auditor) que escala a admin/super_admin o usa herramientas no concedidas.
4. **Contenido no confiable** (correo entrante, documentos, webs, resultados MCP, paquetes) que inyecta instrucciones al LLM para exfiltrar datos o forzar acciones externas.
5. **Atacante en la red local** (on-prem): puertos 8003/5179/8080 y `/api/internal/*`.
6. **Operador de la plataforma**: confiable *(suposición)*.

## 7. Controles existentes

- Aislamiento multiempresa en tres capas (`core/tenancy.py`): filtro ORM `with_loader_criteria` fail-closed, `before_flush`, y RLS con rol `cwp_app` sin `BYPASSRLS`; almacenamiento `t/<tenant_id>/`; caché MCP con clave por empresa; JWT con `tid` y membresía activa exigida.
- `cwp_ctx` de los MCP compartidos lo inyecta el backend y se elimina el que envíe el modelo (`integration_service.apply_ctx`, `shared/tenant_ctx.py`).
- Secretos cifrados con Fernet; `ensure_production_config()` y `forbid_dev_defaults_in_production`; `/docs` cerrado en production.
- Rate limiting (login, refresh, primer admin, alta 5/hora/IP); política de contraseñas; CSRF; CORS restringido.
- Webhook Stripe con verificación de firma; `tls-ask` solo emite certificados para empresas existentes.
- Paquetes `.cwpkg`: lista de extensiones, nombres saneados, firma HMAC opcional (`CWP_PACKAGE_REQUIRE_SIGNATURE`).
- Saneado de entradas externas (`untrusted_input.py`), política PII, guardarraíles de mensajería entre agentes (`docs/mensajeria.md`), presupuestos y concurrencia por empresa, aprobaciones humanas y audit trail.
- Sandboxes de rutas (`LocalFileStore.resolve`, `mcp-servers/shared/fs_sandbox.py`, `web_internal._safe`).

## 8. Fuera de alcance / riesgo aceptado

Pendiente de confirmar. *(Suposición: nada excluido.)*

## 9. Preguntas abiertas

- ¿Qué modo es el despliegue principal (SaaS público, on-prem o ambos)? ¿Exposición real del modo on-prem (LAN, Tailscale, Internet)?
- ¿Debe `CWP_INTERNAL_TOKEN` ser obligatorio y aleatorio? ¿Deben `/api/internal/*` alcanzarse desde fuera de la red Docker?
- ¿Riesgo aceptado: valores por defecto de desarrollo en `.env*.example`, contenido de demo en `paquetes/`, `*.command` y scripts locales?
- ¿Qué integraciones externas están activas en producción?
