# CWP como plataforma online ([[multiempresa]])

Guía para publicar CWP en internet y venderlo por suscripción: cada cliente es una **empresa**
con su subdominio (`https://fincas-duero.cwp.tudominio.com`), sus usuarios, agentes, conocimiento,
conectores y consumo de IA, aislados del resto.

## 1. Requisitos

| Recurso | Mínimo recomendado |
|---|---|
| Servidor | Linux x86_64 o ARM64, 4 vCPU, 16 GB RAM, 100 GB SSD, Docker 24+ con Compose v2.24+ |
| IA | Proveedores en red (OpenAI, Gemini, Qwen…) o un servidor con GPU con Ollama/vLLM |
| DNS | Registro `A` para `cwp.tudominio.com` **y** `*.cwp.tudominio.com` hacia la IP del servidor |
| Puertos | 80 y 443 abiertos (Caddy emite los certificados) |
| Stripe | Cuenta con productos en EUR (se crean solos desde la consola) |
| Google | Proyecto en Google Cloud con cliente OAuth «Aplicación web» (si ofreces Gmail/Sheets/Docs) |

## 2. Arranque

```bash
git clone … cwp && cd cwp
cp .env.saas.example .env.saas
# Rellena lo marcado con ⚠; los secretos con: openssl rand -hex 32
docker compose -f docker-compose.yml -f docker-compose.saas.yml --env-file .env.saas up -d --build
```

1. Abre `https://principal.cwp.tudominio.com/setup` y crea el **operador de la plataforma**
   (tu cuenta; ve el menú *Operador → Plataforma* y puede entrar en cualquier empresa).
2. `https://cwp.tudominio.com` muestra la web pública con los planes y el alta (`/alta`).
   Enlázala desde tu web o copia su formulario: la API es `POST /api/public/signup`.

La primera visita a cada subdominio tarda unos segundos: Caddy pide el certificado a Let's Encrypt
solo si el backend confirma que esa empresa existe (`/api/public/tls-ask`).

## 3. Proveedores de IA (*Plataforma → Proveedores de IA*)

Las claves son **de la plataforma** (se guardan cifradas con `CWP_SECRETS_KEY`) y el consumo de
cada empresa se descuenta de la cuota de tokens de su plan.

| Proveedor | URL base (ya rellena) | Nota |
|---|---|---|
| Servidor local | `http://host.docker.internal:11434/v1` | Ollama / vLLM / LM Studio, sin clave |
| OpenAI (ChatGPT) | `https://api.openai.com/v1` | |
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta/openai/` | Clave de AI Studio |
| Qwen (DashScope) | `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` | |
| Anthropic, Mistral, DeepSeek, OpenRouter | ya configuradas | añade los modelos que quieras ofrecer |
| Azure OpenAI | la de tu recurso | tipo «Azure OpenAI» y versión de API |
| Otro compatible con OpenAI | la que indique | |

Cada modelo se identifica como `proveedor:modelo` (`gemini:gemini-2.5-flash`, `local:gpt-oss:20b`).
*Consultar modelos del servidor* lista los que publica el proveedor. Marca uno como
**predeterminado**: lo usan las empresas que no eligen modelo. Pon precio por millón de tokens para
ver el coste real en el centro de mando.

## 4. Planes (*Plataforma → Planes*)

Vienen tres de ejemplo (Básico 49 €, Profesional 149 €, Empresa 399 €). Por plan:

- precio mensual y días de prueba;
- máximo de usuarios y de agentes (402 al superarlos);
- tokens de IA al mes (al agotarse, los agentes responden que se ha alcanzado la cuota);
- **modelos permitidos**, con patrones: `*`, `local:*`, `openai:gpt-4.1-mini`, `gemini:*`.

*Crear precio* sincroniza el plan con Stripe (producto + precio). Si cambias el importe se crea un
precio nuevo; las suscripciones existentes siguen con el anterior hasta que cambien de plan.

## 5. Cobros con Stripe

1. Claves en `.env.saas`: `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`.
2. Webhook en Stripe → `https://cwp.tudominio.com/api/public/billing/webhook` con los eventos
   `checkout.session.completed`, `customer.subscription.created|updated|deleted`, `invoice.paid`,
   `invoice.payment_failed`. Copia su secreto a `STRIPE_WEBHOOK_SECRET`.
3. Activa el *Customer portal* en Stripe (facturas, método de pago, cancelación).

Ciclo de vida de una empresa:

| Estado | Cuándo | Acceso |
|---|---|---|
| En prueba | tras el alta, durante los días de prueba del plan | completo |
| Activa | suscripción pagada | completo |
| Pago pendiente | falló un cobro | completo, con aviso |
| Suspendida | prueba vencida sin pago, o impago prolongado | solo login, *Empresa* y pago |
| Cancelada | baja de la suscripción | solo login, *Empresa* y pago |

Sin claves de Stripe la plataforma funciona igual: el operador asigna plan y estado a mano.

## 6. Google por empresa

1. Google Cloud Console → *APIs y servicios*: habilita Gmail, Sheets, Docs y Drive.
2. Pantalla de consentimiento (externa) con los ámbitos `gmail.modify`, `spreadsheets`, `documents`,
   `drive`. Para clientes reales hace falta la **verificación de Google** (ámbitos restringidos).
3. Credenciales → *ID de cliente OAuth* tipo **Aplicación web**, URI de redirección
   `https://cwp.tudominio.com/api/public/google/callback`. Copia ID y secreto a `.env.saas`.

Cada empresa, en *Empresa y suscripción → Integraciones*: **Conectar Google** (con la cuenta del
despacho) y **Preparar Drive del despacho** (carpetas, registro maestro y plantillas). Los tokens se
guardan cifrados por empresa; los conectores MCP son compartidos y reciben en cada llamada el token
de la empresa que los usa.

## 7. ContaPlus por empresa

En *Integraciones → ContaPlus → Subir empresa*: código, nombre, comunidad y los ficheros
`SUBCTA.DBF`, `DIARIO.DBF` (o un .zip). Los lotes de asientos que preparan los agentes aparecen en
la misma pantalla para **descargar** el `SUENLACE.DAT`, importarlo en ContaPlus y **marcarlo
importado**. Los datos quedan en `./datos/contaplus/tenants/<empresa>/`.

## 8. Operación

- **Copias**: `docker compose exec postgres pg_dump -U cwp cwp | gzip > cwp-$(date +%F).sql.gz`,
  más los volúmenes `cwp_files` (conocimiento y ficheros) y `./datos`.
- **Actualizar**: `git pull && docker compose -f docker-compose.yml -f docker-compose.saas.yml --env-file .env.saas up -d --build`
  (las migraciones se aplican solas).
- **Nueva empresa a mano**: *Plataforma → Empresas → Nueva empresa* (con plantilla opcional).
- **Plantillas de sector**: cada carpeta de `paquetes/` (p. ej. `fincas`) aparece en el alta y en la
  consola del operador.
- **No cambies `CWP_SECRETS_KEY`**: las claves de IA y los tokens de Google dejarían de descifrarse.

## 9. Seguridad del aislamiento

- Todas las tablas de negocio llevan `tenant_id`. El ORM añade el filtro de empresa a cada consulta
  y **falla cerrado** si no hay empresa en contexto.
- PostgreSQL aplica además **Row-Level Security**: el backend trabaja con el rol `cwp_app` (sin
  `BYPASSRLS`), así que ni una consulta SQL escrita a mano ve filas de otra empresa.
- El token de sesión lleva la empresa (`tid`); usarlo en otro subdominio da 401. Las cookies son
  por subdominio.
- Los conectores MCP compartidos reciben el contexto de empresa del backend; el modelo no puede
  verlo ni falsificarlo (se elimina cualquier valor que intente enviar).
- La caché de resultados MCP y el almacén de conocimiento están separados por empresa.

## 10. Instalación de una sola empresa (Mac, ZGX)

Sin `CWP_BASE_DOMAIN` todo sigue como antes: una empresa (`principal`) con los datos existentes,
sin subdominios ni cobros. `./cwp-mac.sh` y `./cwp.sh` no cambian.

## Notas relacionadas
- [[SECURITY_MODEL]]
- [[despliegue-synology]]
- [[mac-nube]]
- [[paquetes/fincas/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
