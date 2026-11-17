# CWP 3.1 Spider · Mac con IA en la nube

CWP 3.1 corre en Docker en un Mac (MacBook Air incluido) y usa **modelos baratos en la nube**: Gemini
Flash-Lite o Qwen Flash. No hay Ollama, ni modelos locales, ni requisitos de GPU o RAM más allá de Docker.
Todo lo de 3.0 Spider (descubrimiento, propuestas, digital workers) funciona igual.

## 1. Requisitos

| Qué | Dónde |
|---|---|
| Docker Desktop u OrbStack | docker.com/products/docker-desktop · orbstack.dev (más ligero en un Air) |
| git | `xcode-select --install` |
| Clave de **Gemini** | https://aistudio.google.com/apikey (cuenta de Google; activa facturación para salir del nivel gratuito) |
| Clave de **Qwen** (opcional, reserva) | https://modelstudio.console.alibabacloud.com → región **Singapur** → API Key (1M tokens gratis por modelo, 90 días) |

Con una sola clave funciona. Con las dos, la segunda actúa de **reserva** automática cuando la primera
devuelve 429 (cuota), 5xx o timeout.

## 2. Instalación

```bash
cd ~/Documents
git clone -b cwp-3.1-spider https://github.com/igreal/CWP.git CWP_3.1
cd CWP_3.1
./cwp-mac.sh up
```

La primera vez el script:

1. crea `.env.mac` con `JWT_SECRET` y `CWP_SECRETS_KEY` aleatorios;
2. pregunta el proveedor (gemini/qwen) y la clave (no se muestra al teclearla);
3. construye y arranca PostgreSQL, Redis, API, consola y los conectores MCP (incluidos `mcp-m365` y `mcp-jira`);
4. hace una llamada de prueba al modelo y muestra la respuesta;
5. siembra la campaña de demostración de Spider.

Consola: **http://127.0.0.1:5179** · usuario `admin@cognitionworkers.com` · contraseña `CWP_ADMIN_PASSWORD`
de `.env.mac`.

## 3. Modelos y coste

| Referencia | USD / 1M tokens (entrada / salida) | Para qué |
|---|---|---|
| `gemini:gemini-3.1-flash-lite` | 0,25 / 1,50 | **Por defecto**. Buen uso de herramientas |
| `gemini:gemini-3.5-flash-lite` | 0,30 / 2,50 | Alternativa Flash-Lite más reciente |
| `gemini:gemini-3.8-flash` | 0,75 / 3,75 | Agentes con mucha herramienta o razonamiento |
| `qwen:qwen3.8-flash` | 0,15 / 0,47 | **Reserva**. El más barato con contexto largo |
| `qwen:qwen3.7-flash` | 0,03 / 0,13 | Peticiones ≤32K tokens |
| `qwen:qwen3.7-plus` | 0,40 / 1,60 | Qwen más capaz |

Precios de referencia de octubre de 2026 (tramo más bajo); el consumo real por agente y modelo se ve en
la consola (*Centro de mando*). Las tarifas se editan en *Plataforma → Proveedores de IA*.

Cómo se mantiene bajo el coste:

- **Gemini 3** no permite apagar el razonamiento: se acota con `LLM_REASONING_EFFORT=low` (el razonamiento
  se factura como salida). Para que no deje respuestas vacías, las llamadas con razonamiento tienen un
  suelo de `max_tokens` (4096); solo se paga lo que se usa.
- **Qwen** se usa sin razonamiento (`QWEN_ENABLE_THINKING=false`).
- **Spider**: el clasificador solo manda al LLM los artefactos que las reglas y el modelo propio no deciden,
  en lotes de 20, con presupuesto de tokens por campaña. Una campaña de demostración completa (clasificación
  + replay de 20 casos) consume del orden de 100-200 mil tokens: céntimos.

## 4. Comandos

```bash
./cwp-mac.sh up | down | status | logs
./cwp-mac.sh clave gemini            # pide la clave sin mostrarla; también: clave qwen <CLAVE>
./cwp-mac.sh modelo qwen:qwen3.8-flash gemini:gemini-3.1-flash-lite   # por defecto y reserva
./cwp-mac.sh ia                      # proveedores, modelos, precios y prueba de conexión
./cwp-mac.sh test-spider             # tests de Spider y del conector en la nube
./cwp-mac.sh spider-demo             # resembrar la campaña de demostración
./cwp-mac.sh diagnostico             # diagnostico.txt sin secretos
./cwp-mac.sh actualizar              # tras git pull: copia de seguridad, reconstrucción y migraciones
```

## 5. Probar Spider

*Transformación → Descubrimiento*:

1. **Resumen** de la campaña de demostración (empresa ficticia de facturas, 160 facturas).
2. **Etiquetado** → *Reentrenar*.
3. **Procesos → FAC-PROV**: conformidad, pasos fuera de Jira, línea temporal de un caso.
4. **Hallazgos** y **Propuestas** (*Transformación → Propuestas*): aprueba el *triage de entrada*, lanza el
   **Replay** (ahora con el modelo en la nube: segundos en vez de minutos), activa la **Sombra** y pulsa
   **Medir ahora**.

Datos reales: copia una carpeta a `datos/spider/<nombre>` o conecta Microsoft 365 / Jira en
*Descubrimiento → Integraciones* (ver `docs/spider.md`).

## 6. Traer la organización del ZGX

```bash
# ZGX
./cwp.sh export
# Mac
./cwp-mac.sh import cwp-export-AAAAMMDD-HHMMSS.tgz
```

Los agentes con `local:gpt-oss:120b` (o cualquier modelo del proveedor local) pasan al modelo por defecto en
la nube; en la ficha de cada agente se puede fijar otro.

## 7. Privacidad

Con modelos en la nube, el texto que se envía al modelo sale del Mac (a Google o a Alibaba Cloud). En
Spider esto afecta solo al escalón 3 del clasificador (asunto/título seudonimizado y metadatos) y al replay
(narrativa del caso con seudónimos); nunca se envían cuerpos de correo salvo campañas con nivel «muestra» o
«contenido». Para datos que no deben salir, desactiva `SPIDER_LLM_CLASSIFY` o usa el despliegue del ZGX.
Revisa los términos de cada proveedor: en el nivel gratuito de Gemini, Google puede usar los datos para
mejorar sus productos; en el de pago, no.

## 8. Variables (`.env.mac`)

| Variable | Defecto | Uso |
|---|---|---|
| `LLM_PROVIDER` | `cloud` | Lo fuerza `docker-compose.mac.yml` |
| `GEMINI_API_KEY` / `QWEN_API_KEY` / `OPENROUTER_API_KEY` | — | Al menos una |
| `LLM_DEFAULT_REF` | `gemini:gemini-3.1-flash-lite` | Modelo por defecto de la plataforma |
| `LLM_FALLBACK_REF` | otro proveedor con clave | Reserva ante 429/5xx/timeout |
| `LLM_REASONING_EFFORT` | `low` | Gemini 3 |
| `QWEN_ENABLE_THINKING` | `false` | Qwen híbridos |
| `QWEN_BASE_URL` | `dashscope-intl…/compatible-mode/v1` | China continental: `dashscope.aliyuncs.com/compatible-mode/v1` |
| `LLM_REQUEST_TIMEOUT_S` | `120` | Por petición |

## 9. Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| `IA en la nube: FALLO … 401/403` | Clave errónea o sin la API habilitada: `./cwp-mac.sh clave gemini` |
| `429` frecuentes | Nivel gratuito de Gemini: activa facturación o añade la clave de Qwen como reserva |
| `404 model not found` | Modelo retirado o mal escrito: `./cwp-mac.sh ia` lista los dados de alta |
| Qwen `401` desde España | La clave es de la región Singapur: deja `QWEN_BASE_URL` en `dashscope-intl` |
| La consola no abre | `./cwp-mac.sh status` y `./cwp-mac.sh diagnostico` |

## Notas relacionadas
- [[descubrimiento-transformacion]]
- [[despliegue-synology]]
- [[plataforma-saas]]
- [[spider]]
