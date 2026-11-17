# CWP 9.0 — 2bajocero: gap analysis y plan por fases

Base: rama `cwp-8.0` (8.0.4). Fuente de requisitos: nota de Obsidian «2bajocero - Agencia de [[contenidos]] IA» (46 requisitos).
Decisión del usuario: **Subacuático deja de ser una empresa aparte y pasa a ser el vertical V3 (buceo) de 2bajocero**; lo aprendido en Subacuático es la base de los demás verticales.
V4 empleo (Empleo Público Claro), V5 ahorro (Gasto Bajo Cero) y V6 ia (Cognition Workers), decididos el 8-11-2026; se instalan con el mismo kit-base

## 1. Principios

1. **Motor agnóstico** (`.cursor/rules/motor-agnostico-dominio.mdc`). El motor no sabe nada de piezas, cuentas, plataformas ni verticales. Lo que es genérico entra en el motor y lo que es de negocio va al MCP de dominio, a las skills o al knowledge.
2. **Reutilizar antes que inventar.** CWP 8 ya tiene empresa (tenant), departamentos, integraciones cifradas, gobierno de tools MCP, cuotas LLM, tareas programadas, expedientes y bus de mensajería.
3. **Subacuático es el patrón.** Su paquete (12 DW, 37 skills, 11 SOPs), sus MCPs (Meta, TikTok, media, analítica, afiliados, investigación, YouTube, WordPress) y sus mecanismos (modo privado, divulgación IA/afiliación, cola de publicación, puertas de autonomía) se generalizan. No se reescriben.

## 2. Decisión de modelado: vertical = departamento

| Opción | Pros | Contras |
|---|---|---|
| **A. Vertical = `Department` de la empresa 2bajocero** (recomendada) | El aislamiento ya existe (`DepartmentScoped`, knowledge general frente a la de cada departamento, grants). Los datos de Subacuático encajan como el departamento «buceo». Coste por departamento derivable de `LlmUsageEvent` | En 8.0 los agentes pertenecen a un departamento; para tener «agentes únicos» hace falta un agente plantilla versionado que se instancia por vertical, o bien ejecuciones con contexto de departamento |
| B. Vertical = empresa (tenant) | Aislamiento total | Rompe el modelo «empresa matriz», no se comparte nada y tiene 3 facturas o planes |
| C. Vertical solo como dato del MCP de dominio | Motor intacto | Sin aislamiento de knowledge, coste ni permisos: habría que reimplementarlo todo |

**Decisión (confirmada):** opción A. Los agentes **no** se comparten entre departamentos en tiempo de ejecución: el filtro ORM/RLS por departamento (`DepartmentScoped`) haría invisible un agente de otro departamento, y romper eso debilitaría el aislamiento. En su lugar, «agentes únicos» = **una sola definición versionada** (kit base del paquete `2bajocero`) instalada en cada departamento-vertical, más un **conocimiento propio por vertical** (marca, voz, pilares, normas). Cambiar el kit y reinstalar actualiza todos los verticales; V1 hace de canario. Cumple el requisito 5 («ningún prompt base nombra un vertical») y el 3 en su criterio («el mismo agente trabaja en dos verticales sin cambiarlo»).

Serie, Pieza, Lote, Publicación y Cuenta son **entidades de dominio**: viven en un MCP `contenidos` (BD propia por tenant, con `vertical` obligatorio = slug del departamento) y no en el modelo del motor.

## 3. Gap de los 46 requisitos

Estado: **E** existe · **P** parcial · **F** falta. Capa: **Motor** (genérico CWP) · **MCP** (dominio 2bajocero) · **Skill/KB** (skills y knowledge de los agentes) · **Ops** (despliegue y operación).

| # | Requisito | Prioridad (nota) | Estado | Capa | Qué hay en CWP 8 / qué falta |
|---|---|---|---|---|---|
| 1 | Config de vertical versionada con esquema | MVP | P | Motor + KB | `Department.settings` (JSON) sin esquema. Falta un esquema validado (marca, voz, pilares, KPIs, cadencia, overlay, centro de coste) y su carga desde un fichero del paquete |
| 2 | Serie/Pieza/Lote/Lead magnet/Producto en BD, con vertical_id | MVP | P | MCP | Subacuático tiene piezas en ficheros más `metadatos` y una cola SQLite. Falta la BD relacional del MCP `contenidos` con `vertical` NOT NULL |
| 3 | Contexto por ejecución (vertical, serie, pieza) | MVP | P | Motor | `AgentRun.context` existe. Falta que el run fije el departamento y que el resolver inyecte la config del vertical |
| 4 | Herencia global → empresa → vertical → serie | Después | F | Motor | Solo hay settings planos |
| 5 | Agentes únicos sin datos de vertical | MVP | P | Skill/KB | Los DW de Subacuático nombran el buceo en sus prompts. Hay que reescribirlos como genéricos, con el vertical en el knowledge |
| 6 | Registro de tools/MCP/skills con permisos por rol y vertical | MVP | P | Motor | `mcp_governance` (lectura / escritura interna / efecto externo) y grants por agente existen. Falta la dimensión «vertical» |
| 7 | Versionado de agentes en git, rollback, V1 canario | MVP | P | Motor + Ops | `Skill.history`, `.cwpkg` con versiones e instalar/revertir, exportación de agentes. Falta el flujo de canario por vertical |
| 8 | Namespaces de knowledge con filtro duro y test anti-fuga | MVP | P | Motor | Knowledge general frente a la de cada departamento con `knowledge_access`. Falta un test anti-fuga entre departamentos en el retriever |
| 9 | Biblioteca de ganadores con flag de compartir | Después | F | MCP + KB | — |
| 10 | Máquina de estados por pieza, cola persistente, reintentos, idempotencia, dead-letter | MVP | P | MCP (estados) + Motor (cola) | El motor tiene runs persistentes, bus con reintentos y expedientes. La `Cola` de Subacuático tiene estados, pero el id es un `uuid`: **no es idempotente por (pieza, cuenta)**. Faltan la máquina de estados de la pieza en el MCP, la clave de idempotencia y el dead-letter |
| 11 | Planificador de calendario de 14 días por vertical | MVP | P | Skill + tareas | `scheduled_tasks` (cron) y la skill de planificación de Subacuático (DW-02). Falta parametrizarlo por cadencia de vertical |
| 12 | Colas con prioridad y concurrencia por vertical | Después | P | Motor | Hay concurrencia por tenant (`runtime_quota`). Falta por departamento |
| 13 | Gestor GPU (un worker, tipos de job) | MVP | F* | Ops | *Solo aplica si se usa Ollama o ComfyUI local. Con Gemini/Higgsfield por API pasa a «Después» |
| 14 | Guardarraíles ejecutables global + overlay (pass/fail) | MVP | P | MCP + KB | `comprobar_divulgacion` es ejecutable y hay guardarraíles en texto en skills. Falta un validador de políticas con reglas por vertical (claims médicos en V2, financieros en V1) |
| 15 | Puerta de publicación (QA + etiqueta IA + aprobación) | MVP | P | MCP + Motor | Modo privado (`SUBACUATICO_MODO_PUBLICACION`) y aprobación de efecto externo en `mcp_governance`. Falta la comprobación conjunta de las tres condiciones en `programar` |
| 16 | Bandeja de aprobación por lote (web/Telegram) | MVP | P | Motor + MCP | Hay aprobación de mensajes y efectos en la consola, pero es una a una. Faltan el lote y Telegram |
| 17 | Proveniencia por pieza | MVP | P | MCP | `_registrar_ia` (prompt, modelo, fichero) y `registrar_publicacion`. Faltan la versión del agente, el aprobador y la fecha |
| 18 | Control de originalidad | Después | F | MCP | — |
| 19 | Producción de assets (carrusel HTML→PNG, TTS, ffmpeg, imagen) | MVP | P | MCP | `media_*`: imagen Gemini, clip Veo, locución, stock Pexels, `media_componer_imagen` y `media_montar_video` (ffmpeg). Faltan plantillas de carrusel multipágina y plantillas de marca por vertical; ComfyUI no existe |
| 20 | Capa de publicación abstracta | MVP | P | MCP | Los MCP por red (`ig_programar`, TikTok `publicar`) son independientes. Falta una interfaz común |
| 21 | Bot de Telegram (lead magnets, aprobación, captación) | MVP | F | MCP | No hay nada de Telegram en el repo |
| 22 | Ingesta de métricas por pieza/vertical | Después | P | MCP | Stats de IG/TikTok/YouTube, GA4 y métricas por pieza (Subacuático). Falta agregarlas por vertical |
| 23 | Webhooks de cobro (Gumroad/Hotmart) | Después | P | MCP | `afiliados_server` importa ingresos. Falta el webhook de productos digitales |
| 24 | Secretos por vertical, invisibles al agente | MVP | P | Motor | Integraciones cifradas por tenant con contexto MCP. Pero `meta_server._cred()` lee **un solo fichero de credenciales** (`cargar_cred("instagram")`). Faltan los secretos por departamento/cuenta |
| 25 | Permisos por rol y vertical sobre cuentas | Después | F | MCP | — |
| 26 | Backups con restauración probada | Después | P | Ops | Backups de BD y ficheros en la plataforma (docs SaaS). Falta una restauración probada en un entorno limpio |
| 27 | Trazas etiquetadas por vertical/serie/pieza/agente/versión | MVP | P | Motor | Trazas por run y agente. Falta etiquetar el departamento y las claves de contexto |
| 28 | Coste por vertical | Después | P | Motor | `LlmUsageEvent` por tenant y agente. Falta el departamento y el coste de las APIs externas (Higgsfield, Veo) |
| 29 | Alertas (cola, cuenta suspendida, métricas) | Después | P | Motor + MCP | `notices` en consola. Falta el canal Telegram |
| 30 | Alta de vertical por plantilla | MVP | P | Motor + paquete | Hay creación de departamentos y paquetes `.cwpkg`. Falta el scaffold de config, namespace, cuentas y calendario |
| 31 | Regresión con piezas de referencia | Después | F | Ops | — |
| 32 | Registro de cuentas (vertical, plataforma, estado, cuota, ventana, ref. secreto) | MVP | F | MCP | Hoy hay una cuenta por red en total |
| 33 | Tool `listar_destinos` | MVP | F | MCP | — |
| 34 | Verificación de identidad antes de publicar | MVP | P | MCP | `ig_cuenta` y la cuenta de TikTok devuelven la identidad. Falta comparar con el handle esperado antes de publicar |
| 35 | Gestor de tokens por cuenta con renovación y alerta | MVP | P | MCP + Motor | `_cred()` de IG refresca el token si quedan menos de 15 días. Falta por cuenta, con renovación programada y alerta |
| 36 | Interfaz común con adaptadores Meta/TikTok proveedor/Telegram | MVP | P | MCP | = 20 |
| 37 | Distribución formato×plataforma, variante por cuenta | MVP | F | MCP + Skill | — |
| 38 | Cuotas y salud por cuenta, pausa automática | MVP | P | MCP | `ig_limite` (`content_publishing_limit`). Falta la pausa por errores |
| 39 | Calentamiento de cuentas nuevas | Después | F | MCP | — |
| 40 | Kill switch por cuenta y global | MVP | P | Motor + MCP | El modo privado es un kill switch global por variable de entorno y requiere redeploy. Falta uno en caliente por cuenta y global |
| 41 | Router de modelos con presupuesto por vertical y fallback | MVP | P | Motor | `llm_router` (proveedor, plan, cuota, fallback) y `runtime_quota` (presupuesto diario por tenant con pausa). Faltan las capacidades nombradas y el presupuesto por departamento |
| 42 | Cliente Higgsfield (cola, 20 concurrentes, saldo) | MVP | F | MCP | — |
| 43 | Etiquetado IA automático por plataforma | MVP | P | MCP | TikTok `is_aigc` y `comprobar_divulgacion`. Faltan Meta (etiqueta «Hecho con IA») y Telegram |
| 44 | Atribución UTM/deep links | Después | P | MCP | Enlaces de afiliado y clics GA4. Faltan UTM por cuenta y pieza |
| 45 | Informe semanal automático | Después | P | Skill | La skill semanal de analítica de Subacuático (DW-07). Falta por vertical y global |
| 46 | Tests de contrato diarios contra APIs | Después | F | Ops | — |

**Resumen:** de los 46, **0 están completos**, **33 son parciales** y **13 faltan**. Ninguno parte de cero en lo genérico: la mayor parte del trabajo es generalizar Subacuático de 1 cuenta a N cuentas por vertical y crear el MCP de dominio `contenidos`.

## 4. Lo aprendido en Subacuático

| Se reutiliza tal cual | Se generaliza | Se corrige |
|---|---|---|
| MCP media (Gemini imagen, Veo, TTS, ffmpeg, Pexels) | `shared/subacuatico.py` → `shared/contenidos.py`: piezas, metadatos y cola parametrizados por vertical | Cola de publicación: clave idempotente (pieza, cuenta) en lugar de `uuid` |
| Analítica, afiliados, investigación, YouTube, WordPress | Credenciales: de un fichero por red a uno **por cuenta** (secreto por departamento) | Modo privado: de variable de entorno a kill switch en caliente por cuenta y global |
| Divulgación IA/afiliación (`comprobar_divulgacion`) | Los 12 DW → 7+2 agentes genéricos sin nombrar el buceo; el buceo pasa al knowledge del vertical | Etiqueta IA en Meta |
| Hoja de ruta por puertas (sombra → privado → público con aprobación → supervisión) | Paquete `subacuatico-afiliados` → paquete `2bajocero` con el vertical buceo como primer departamento | |
| Presupuesto por pieza y revisión semanal de coste (IMP-02) | | |

**Migración de Subacuático:** sus datos (piezas, colas, credenciales) pasan al departamento «buceo» de la empresa 2bajocero. Se hace en PRE primero y con copia previa, según `AGENTS.md`: no se borran volúmenes y el despliegue en PRO solo se hace con orden explícita.

## 5. Plan por fases

### Fase 0 — Arranque operativo (48 h, sin código nuevo)
- Usar el scheduler externo de la nota (día 2), o los MCP actuales de Subacuático en modo privado, para el vertical buceo.
- Crear las 12 cuentas y conseguir el acceso a la API de TikTok mediante proveedor.
- **No** cuenta como MVP de CWP 9.

### Fase 1 — Cimientos genéricos del motor (CWP 9.0-alpha)
Requisitos 3, 6, 8, 24, 27, 28 (etiquetas), 41 (presupuesto por departamento) y 1 (esquema).
- Presupuesto diario de IA por departamento con corte automático y aviso (extensión de `runtime_quota`; el gasto ya se registra por departamento en `LlmUsageEvent`).
- Paquetes `.cwpkg`: varios departamentos pueden compartir el mismo kit base y añadir su conocimiento propio (overlay por área).
- Test anti-fuga de conocimiento entre departamentos.
- La config de marca/voz/pilares del vertical vive en el conocimiento del vertical (no en el motor); su validación la hará el MCP `contenidos` (fase 2).
- **Puerta:** un mismo agente ejecutado en V1 y V2 ve solo su knowledge, sus secretos y su presupuesto.

### Fase 2 — MCP de dominio `contenidos` + migración de Subacuático
Requisitos 2, 10, 17, 32, 33, 34, 35, 38, 40 y 15.
- BD de Serie, Pieza, Lote, Publicación y Cuenta, con máquina de estados de la pieza y proveniencia.
- Registro de cuentas, `listar_destinos`, verificación de identidad, tokens por cuenta, cuotas y salud, kill switch, y puerta de publicación con las tres condiciones.
- Migrar Subacuático a vertical V3 en PRE.
- **Puerta:** un reintento no duplica ninguna publicación, y publicar en una cuenta de otro vertical se rechaza.

### Fase 3 — Publicación multicuenta y producción
Requisitos 20/36, 37, 43, 19, 42, 21 y 16.
- Interfaz común de publicación con adaptadores Meta, TikTok (proveedor) y Telegram.
- Distribuidor con matriz formato×plataforma y variantes por cuenta.
- Plantillas de carrusel de marca, cliente de Higgsfield y bot de Telegram (lead magnets y aprobación por lote).
- **Puerta:** un lote de 30 piezas se aprueba en unas 2 h y se publica en 12 cuentas.

### Fase 4 — Agentes y alta de verticales
Requisitos 5, 7, 11, 14 y 30.
- 7+2 agentes genéricos y versionados, con V1 como canario.
- Planificador de 14 días por cadencia de vertical.
- Validador de políticas con overlay por vertical.
- Scaffold de vertical en el paquete `2bajocero`.
- **Puerta:** se añade un vertical 4 sin tocar ningún agente.

### Fase 5 — Escala y mejora (Después)
Requisitos 4, 9, 12, 13, 18, 22, 23, 25, 26, 28 (informe), 29, 31, 39, 44, 45 y 46.

## 6. Decisiones abiertas

1. **Vertical = departamento** (sección 2): ¿confirmas?
2. **Agentes únicos:** resuelto — kit base compartido instalado por departamento + conocimiento propio por vertical (sección 2).
3. **Planificador y Distribuidor:** ¿son agentes propios (7+4) o skills del Editor jefe y del Publicador? Recomiendo skills.
4. **TikTok:** ¿qué proveedor con app auditada?
5. **Mascotas frente a buceo:** queda resuelto en favor de buceo al integrar Subacuático.
6. **Datos B2B confidenciales** sin enviarse a APIs externas: requieren un modelo local (Ollama) y, con ello, el requisito 13 pasa a MVP.
7. Las cifras de la nota (precios, límites de plataforma, regulación) están **sin verificar** y hay que comprobarlas antes de tomar decisiones comerciales.

**Skills de ideación por vertical (8-11-2026, paquete 0.3.0):** cada departamento trae en `conocimiento_departamentos/<vertical>/skills/` sus propias SK-INVESTIGAR-TEMAS, SK-PUNTUAR-IDEA, SK-MANTENER-BACKLOG y SK-VIGILAR-TENDENCIAS (fuentes RSS y oficiales verificadas, calendario, mezcla, formatos, rúbrica ponderada sobre 100 con puertas eliminatorias y caducidad); sustituyen a la versión genérica del kit con el mismo id. Las áreas de skills cuelgan de la marca de cada departamento (`pymetodica/`, `pausa-util/`, `subacuatico/`, `empleo-publico-claro/`, `gasto-bajo-cero/`, `cognition-workers/`). La instalación de un `.cwpkg` descubre en vivo los esquemas de las tools MCP.

**Backlog sin Google Sheets (8-11-2026, paquete 0.4.0):** decisión de Israel: los backlogs de todos los departamentos de 2bajocero viven en la BD de [[MCP-CONTENIDOS]], nada de Sheets. El MCP añade código legible por departamento (`contenidos_configurar`, prefijo en KB-MARCA), estado `borrador`, `pieza_actualizar`, `backlog_listar`/`backlog_resumen` y registros (emision, compromiso, metrica, conclusion, radar). Kit-base y skills de los 6 departamentos reescritos; MCP-SHEETS fuera del paquete; seguimiento del [[SOP-01]] desde `backlog_listar`. Detalle en `docs/contenidos.md` y KB-BACKLOG 3.0.

## Notas relacionadas
- [[SECURITY_MODEL]]
- [[cwp-5.0]]
- [[descubrimiento-transformacion]]
- [[multiempresa]]
