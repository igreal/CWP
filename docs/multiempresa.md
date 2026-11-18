# Multiempresa · diseño técnico

Resumen para desarrolladores. La guía de despliegue y operación está en `plataforma-saas.md`.

## Modelo

| Tabla | Ámbito | Contenido |
|---|---|---|
| `tenants` | plataforma | slug (subdominio), nombre, estado, plan, prueba, Stripe, modelo de IA por defecto, `settings` (`storage_prefix`, `org_name`) |
| `tenant_memberships` | plataforma | usuario ↔ empresa con su rol en esa empresa (`is_owner`, `is_active`) |
| `plans` | plataforma | precio, prueba, límites (usuarios, agentes, tokens/mes), `allowed_models` |
| `llm_providers` | plataforma | proveedor OpenAI-compatible o Azure, clave cifrada, modelos y precios |
| `tenant_integrations` | empresa | credenciales cifradas por servicio (Google) |
| `billing_events` | plataforma | eventos de Stripe procesados (idempotencia) |
| resto (agentes, skills, conocimiento, MCP, organigrama, ciclos, auditoría, consumo…) | empresa | columna `tenant_id` (mixin `TenantScoped`) |

`users` es global: una persona puede pertenecer a varias empresas con roles distintos. `User.role_id`
es un `hybrid_property` que lee/escribe la membresía de la empresa en contexto. `users.is_superadmin`
identifica al **operador** de la plataforma.

## Resolución de empresa (`TenantMiddleware`)

1. Subdominio de `CWP_BASE_DOMAIN` (`X-Forwarded-Host` o `Host`).
2. Cabecera `X-CWP-Tenant` (solo si `CWP_ALLOW_TENANT_HEADER`; desactivada en SaaS).
3. Dominio raíz o subdominio reservado → sin empresa (web pública, webhooks, operador).
4. Otro host (instalación sin dominio) → `CWP_DEFAULT_TENANT`.

404 si no existe; 402 si no está en `trial|active|past_due`, salvo `/api/auth/`, `/api/tenant/info`
y `/api/tenant/billing`. El JWT lleva `tid` y `get_current_user` exige membresía activa.

## Aislamiento (dos capas)

- **ORM** (`app/core/tenancy.py`): `do_orm_execute` añade `with_loader_criteria(TenantScoped, tenant_id == actual)`
  a toda SELECT/UPDATE/DELETE ORM; sin contexto lanza `TenantContextError` (también en subconsultas
  `count()`); `before_flush` rellena o valida `tenant_id` al insertar. `system_scope()` desactiva el
  filtro para tareas de plataforma.
- **PostgreSQL RLS**: política `cwp_tenant_isolation` en cada tabla de empresa; al empezar cada
  transacción el backend hace `SET LOCAL ROLE cwp_app` y fija `app.tenant_id` (o `app.bypass_rls`
  en `system_scope`). Se vuelve a sincronizar si el contexto cambia a mitad de transacción.
- Contexto con `contextvars`; los hilos se lanzan con `copy_context().run`.

## Almacenamiento

- Conocimiento y ficheros: `TenantPrefixedStorage` antepone `t/<tenant_id>/` (la empresa heredada usa
  prefijo vacío para conservar sus rutas).
- Caché Redis de resultados MCP: la clave incluye la empresa.
- ContaPlus: `CONTAPLUS_DATA_ROOT/tenants/<slug>/`.
- Google: tokens OAuth cifrados en `tenant_integrations`; alias de recursos en
  `GOOGLE_AUTH_DIR/tenants/<slug>/recursos.json`.

## Conectores MCP compartidos

Las tools decoradas con `@tenant_tool` (`mcp-servers/shared/tenant_ctx.py`) declaran un parámetro
oculto `cwp_ctx`. El backend (`integration_service.apply_ctx`) elimina cualquier `cwp_ctx` que
envíe el modelo y, si la tool lo declara, inyecta
`{"tenant", "tenant_id", "legacy", "google": {"token"}}` con un token de acceso vigente de la
empresa (renovado con su refresh token). El parámetro se oculta del esquema que ve el modelo y de
la auditoría. Sin contexto (instalación de una empresa) los MCP funcionan como antes.

## Conector de IA (`services/llm/llm_router.py`)

- Referencia de modelo `proveedor:modelo`; sin prefijo usa el proveedor predeterminado.
- Orden de elección: modelo del agente → modelo por defecto de la empresa → predeterminado de la plataforma.
- `resolve()` comprueba que el proveedor esté activo y que el modelo encaje en `plan.allowed_models`.
- `check_quota()` compara los tokens del mes (`llm_usage_events`) con `plan.monthly_tokens`.
- Clientes `OpenAI`/`AzureOpenAI` cacheados por proveedor; claves cifradas con Fernet (`CWP_SECRETS_KEY`).
- Sin proveedores en BD se usa la configuración clásica de `.env`.

## Cobros (`services/billing_service.py`)

Checkout de suscripción (con los días de prueba restantes), cambio de plan con prorrateo si ya hay
suscripción, portal de cliente y webhooks idempotentes que actualizan estado, plan y fin de periodo.
`run_ticker` suspende cada hora las pruebas vencidas sin suscripción.

## API

| Prefijo | Quién | Para qué |
|---|---|---|
| `/api/public` | cualquiera | info, planes, plantillas, disponibilidad de subdominio, alta, webhook Stripe, `tls-ask`, vuelta OAuth de Google |
| `/api/tenant` | usuarios de la empresa | datos, modelo de IA, suscripción, mis empresas |
| `/api/tenant/integraciones` | usuarios con *Ajustes* | Google (conectar, preparar Drive, desconectar), ContaPlus (DBF y lotes) |
| `/api/superadmin` | operador | empresas, plantillas, planes, proveedores de IA, resumen (MRR) |

## Migración

`alembic/versions/021_multiempresa.py` crea las tablas de plataforma, la empresa por defecto con los
datos existentes, añade `tenant_id` con relleno, pasa `users.role_id` a membresías, cambia las
unicidades a «por empresa» y, en PostgreSQL, crea el rol `cwp_app` y las políticas RLS.

## Tests

`backend/tests/test_multiempresa.py` (aislamiento ORM y RLS, escritura cruzada, conector de IA y
plan, cuota, webhooks, alta pública, contexto MCP no falsificable, caché, OAuth state, ContaPlus) y
`mcp-servers/tests/test_tenant_ctx.py`.

## Notas relacionadas
- [[plan-2bajocero]]
- [[descubrimiento-transformacion]]
- [[mac-nube]]
- [[spider]]
