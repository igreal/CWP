# Descubrimiento y Transformación · diseño técnico

> **Estado:** implementado en CWP 3.0 Spider (rama `cwp-3.0-spider`). Guía de operación y diferencias con este diseño: [`spider.md`](spider.md).

Módulo de CWP 3.0 (Spider) que reconstruye los **procesos reales** de una empresa a partir de sus sistemas (correo, SharePoint/OneDrive, Jira, ficheros), detecta cuellos de botella y trabajo en la sombra, y propone **intervenciones** sobre el mapa CWM: abandonar, rediseñar, automatizar, ampliar un digital worker existente o crear uno nuevo.

El módulo **solo propone**. Todo lo que produce entra en las entidades que ya existen (procesos, pasos, agentes, skills, conocimiento, expedientes) como borrador, y una persona lo aprueba en cada puerta. Ningún agente se activa solo.

## Encaje con lo que ya existe

| Pieza de CWP 1.5 | Papel en el módulo |
|---|---|
| `org_processes` / `org_process_steps` (DARA, autonomía 0–5, carriles) | Proceso oficial contra el que se compara el real, y destino de los procesos descubiertos. Las métricas medidas se escriben en el paso. |
| `org_positions` (job description, responsabilidades) | Los actores seudonimizados se agregan por puesto, nunca por persona. |
| Métrica «digital workers por construir» (`org_service.aggregate`) | El módulo la alimenta: cada propuesta aprobada de tipo `delegar` rellena `dara` y `target_level` en el paso. |
| `agents` (`status=prototipo`, `enabled`) | Los agentes propuestos nacen como `prototipo` y `enabled=false`. |
| `skills` (`flujo`, `done_when`, `required_tools`, `guardrails`) | Las skills nuevas propuestas usan este mismo contrato. |
| `knowledge_areas` | Área `procesos/` donde el Analista escribe el proceso real (Memory Crystal). |
| Expedientes (`cases`, `delegar_trabajo`, humano en sombra) | Orquestación de los agentes del módulo y fase de sombra de los agentes generados. |
| `agent_runs.dry_run` | Reproducción de casos históricos sin efectos externos. |
| Gobierno MCP (`read`/`write`/`external`, fail-closed) | Los conectores nuevos y las tools de los agentes generados siguen el mismo gobierno. |
| `tenant_integrations` (credenciales cifradas) | Credenciales de Microsoft 365 y Jira por empresa. |
| `llm_router` y `llm_usage` | Toda llamada al modelo pasa por el router (plan, cuota) y se contabiliza con la etiqueta de la campaña. |
| RLS y `TenantScoped` | Todas las tablas nuevas tienen ámbito de empresa. |

## Ciclo

```
Descubrir → Entender → Proponer → Validar → Desplegar → Medir ─┐
    ▲                                                           │
    └───────────────────────────────────────────────────────────┘
```

| Fase | Quién | Resultado |
|---|---|---|
| Descubrir | `discovery_worker` (determinista) | Eventos y artefactos normalizados, seudonimizados y correlacionados |
| Entender | Clasificador + motor de minería + DW-T2 Analista | Casos, variantes, conformidad, hallazgos, proceso real documentado |
| Proponer | DW-T3 Arquitecto | Oportunidades puntuadas y propuestas de intervención |
| Validar | DW-T4 Evaluador + responsable humano | Reproducción histórica en `dry_run` y fase de sombra con medida de aceptación |
| Desplegar | Responsable humano | Agente activado y nivel de autonomía actualizado en el paso |
| Medir | `discovery_worker` en modo continuo | Antes/después por paso. Las regresiones vuelven al Arquitecto. |

La araña sigue en marcha después de desplegar. Eso convierte el módulo en **aprendizaje a nivel de proceso** y no en una auditoría puntual.

## Componentes

| Componente | Tipo | Ubicación propuesta |
|---|---|---|
| Ingestores M365, Jira, ficheros, Gmail | Servicio determinista | `backend/app/services/discovery/ingest/` |
| Normalización, seudonimización, correlación | Servicio determinista | `backend/app/services/discovery/` |
| Clasificador (reglas, modelo, LLM) | Servicio | `backend/app/services/discovery/classify/` |
| Motor de minería (pm4py) | Contenedor aparte | `discovery-mining` (ver *Decisiones abiertas*, licencia) |
| Conectores MCP de consulta | MCP `FastMCP` | `mcp-servers/servers/m365_server.py`, `jira_server.py` |
| Digital workers DW-T1…T4 | Agentes CWP | Paquete `paquetes/transformacion` |
| Tools internas del módulo | Como `case_tools.py` | `backend/app/services/discovery/tools.py` |
| Consola | React | `frontend/src/pages/descubrimiento/` |

La araña **no es un agente**. El rastreo masivo no pasa por llamadas MCP de un LLM porque sería lento, caro y no determinista. Los ingestores llaman a las API directamente y comparten clientes con los MCP (`mcp-servers/shared/m365_client.py`, `jira_client.py`). Los MCP exponen consultas puntuales que después heredan los agentes generados.

## Fuentes y permisos

| Fuente | Integración | Permisos (nivel metadatos) | Permisos (nivel muestra o contenido) |
|---|---|---|---|
| Correo O365 | Graph, app-only, `delta` por carpeta | `Mail.ReadBasic.All` (cabeceras, sin cuerpo ni adjuntos) | `Mail.Read` + *Application Access Policy* limitada al grupo del piloto |
| SharePoint / OneDrive | Graph, `delta` por drive | `Sites.Selected` (sitios concedidos uno a uno) | Igual, más descarga de contenido |
| Jira | REST v3 (Cloud) o v2 (Data Center), `changelog` | Token de servicio con lectura de los proyectos de la campaña | Igual |
| File systems | Montaje de solo lectura en el contenedor del worker | `stat`, hash | Lectura de contenido por extensión |
| Gmail (empresas en Google) | Reutiliza `google_client` y el token de `tenant_integrations` | `gmail.metadata` | `gmail.readonly` |

- Credenciales en `tenant_integrations` con `service = "m365" | "jira"`, cifradas con Fernet como las de Google.
- El `microsoft_oauth` actual solo sirve para el login (`User.Read`). El módulo necesita un registro de aplicación aparte con permisos de aplicación.
- Teams (chats y canales) queda fuera de la primera versión. Es la principal fuente de coordinación que falta, pero requiere aprobación de API protegida de Microsoft.

## Campañas y alcance

Todo descubrimiento ocurre dentro de una **campaña**, que fija qué se lee, con qué profundidad y con qué base legal.

| Campo | Contenido |
|---|---|
| `fuentes` | Buzones, sitios, proyectos Jira y rutas incluidos |
| `exclusiones` | Buzones personales, carpetas privadas, etiquetas de sensibilidad de M365, asuntos marcados como privado o confidencial |
| `nivel_contenido` | `metadatos` (por defecto) · `muestra` · `contenido` |
| `ventana` | Fecha de inicio y fin del histórico; `continua` para la medición posterior |
| `claves_correlacion` | Expresiones propias de la empresa: `[A-Z]+-\d+` (Jira), `F-\d{4}-\d{4}` (facturas), referencias de expediente… |
| `base_legal` | Referencia a la EIPD, fecha y persona que aprueba, información a la plantilla |
| `retencion_dias` | Borrado automático de eventos y muestras |
| `presupuesto_tokens` | Tope de LLM de la campaña |

**Puerta de arranque:** una campaña no pasa a `en_curso` sin `base_legal.eipd_ref` y `base_legal.aprobado_por`. Lo comprueba el servicio, no la consola.

## Modelo de datos · migración `024_descubrimiento`

Todas las tablas son `TenantScoped`, con política RLS `cwp_tenant_isolation`.

| Tabla | Contenido principal |
|---|---|
| `discovery_campaigns` | nombre, estado (`borrador · en_curso · pausada · continua · cerrada`), configuración de alcance (tabla anterior), responsable (`owner_user_id`), `case_id` del expediente de la campaña |
| `discovery_sources` | `campaign_id`, `kind` (`m365_mail · sharepoint · onedrive · jira · fs · gmail`), `config`, `cursor` (deltaLink o fecha de changelog), `last_sync`, `status`, `error` |
| `discovery_actors` | seudónimo (`A-0042`), `actor_hash` (HMAC por empresa), `kind` (`interno · externo · sistema`), `position_id` y `unit_id` si se pudo mapear con `org_people` |
| `discovery_actor_keys` | `actor_id` y email cifrado. Solo se lee con `DISCOVERY_REIDENTIFY`. |
| `discovery_artifacts` | `source_id`, `external_id`, `kind` (`email · adjunto · fichero · issue · comentario`), título redactado, ruta, mime, tamaño, `content_hash`, `version_count`, `editor_count`, `first_seen`, `last_modified`, `location_kind` (`biblioteca · bandeja · temporal · proyecto`), `external_audience`, `clase`, `clase_confianza`, `clase_metodo` (`reglas · modelo · llm · humano`), `clase_evidencias` |
| `discovery_events` | `ts`, `actor_id`, `action` (`envia · responde · reenvia · crea · edita · versiona · comparte · transiciona · comenta · asigna`), `artifact_id`, `source_id`, `keys` (claves de correlación encontradas), `case_id`, `activity` (etiqueta de actividad asignada) |
| `discovery_links` | `from_artifact_id`, `to_artifact_id`, `kind` (`mismo_hash · version_de · adjunto_de · responde_a · referencia_url · menciona_clave`), `peso` |
| `discovery_cases` | `campaign_id`, `key`, `process_id` (oficial al que se asocia, o `null`), `start_ts`, `end_ts`, `n_events`, `lead_time_s`, `variant_id` |
| `discovery_variants` | `process_id`, firma de la secuencia de actividades, frecuencia, `lead_time_p50/p90` |
| `discovery_findings` | `kind` (`desvio · cuello · sombra · retrabajo · handoff · no_documentado`), `process_id`, `step_key`, `metrics`, `evidence_case_ids`, `severidad` |
| `discovery_opportunities` | `finding_ids`, `patron`, `factores` (`frecuencia, esfuerzo, regularidad, datos, riesgo`, de 1 a 5), `score`, `estado` |
| `discovery_labels` | `artifact_id`, `clase`, `user_id`: conjunto de entrenamiento y evaluación |
| `transformation_proposals` | `opportunity_id`, `intervencion` (DARA), `payload` (contrato de abajo), `target_agent_id` (si amplía), `draft_agent_id`, `estado`, `decision`, `decidido_por`, `decidido_en`, `kpis_base`, `kpis_objetivo` |
| `transformation_evaluations` | `proposal_id`, `tipo` (`replay · sombra`), `casos`, `aceptacion`, `metricas`, `veredicto` |

Cambios en tablas existentes:

- `org_processes.status`: nuevo valor `descubierto` y columna `discovered_campaign_id`.
- `org_process_steps`: nueva columna `medido` (`{freq_mes, duracion_p50, espera_p50, fuera_de_sistema, retrabajo_pct, medido_en}`).

**Sin contenido en el event store.** Cuerpos y textos solo se guardan con `nivel_contenido ≥ muestra`, en `TenantPrefixedStorage` bajo `t/<tenant_id>/discovery/<campaign_id>/`, con la retención de la campaña. Para un piloto (10 buzones, 1 año) se esperan del orden de cientos de miles de eventos, que Postgres maneja sin problema con índices `(tenant_id, ts)` y `(tenant_id, case_id)`.

## Ingesta (`discovery_worker`)

El ticker existente (`run_ticker`) lanza por empresa y fuente una sincronización incremental, con el mismo patrón de `scheduled_tasks` (compare-and-set, hilo aparte, contexto de empresa).

1. **Delta**: pide los cambios desde `cursor` y lo guarda al final del lote.
2. **Normalización**: convierte cada elemento en artefactos y eventos.
3. **Seudonimización**: `actor_hash = HMAC(clave_empresa, email_normalizado)`. El email solo se guarda cifrado en `discovery_actor_keys`.
4. **Mapeo a puesto**: cruza con `org_people.email` para fijar `position_id` y `unit_id`.
5. **Hash**: SHA-256 de adjuntos y ficheros (con contenido) o `quickXorHash` de Graph (con metadatos).
6. **Claves de correlación**: aplica las expresiones de la campaña a asunto, nombre, ruta y título.
7. **Enlaces**: hash coincidente, URLs de SharePoint en correos, versión de, respuesta a.
8. **Filtro de ruido**: notificaciones automáticas (cabeceras `Auto-Submitted`, remitentes `noreply`, correos de Jira que duplican eventos de Jira) se marcan `clase = ruido` y no generan casos.

| Fuente | Artefactos | Eventos |
|---|---|---|
| Correo | email, adjunto | envia, responde, reenvia |
| SharePoint / OneDrive | fichero | crea, edita, versiona, comparte |
| Jira | issue, comentario, adjunto | crea, transiciona, asigna, comenta |
| File system | fichero | crea, edita (por `mtime`; sin autor fiable salvo ACL) |

## Clasificación

Clases: `entregable · coordinacion · produccion · estado · ruido`.

| Escalón | Cómo | Se queda si |
|---|---|---|
| 1. Reglas | YAML por empresa, editable en la consola. Señales: ubicación, `version_count`, `editor_count`, audiencia externa, consumo aguas abajo (adjunto a issue cerrado, enviado fuera), longitud del hilo, tamaño del mensaje | Regla con confianza ≥ 0,9 |
| 2. Modelo | Rasgos del escalón 1 más embeddings locales (Ollama, p. ej. `bge-m3`) con gradient boosting, entrenado con `discovery_labels` | Probabilidad ≥ 0,8 |
| 3. LLM | Llamada de servicio por lotes vía `llm_router`, salida JSON `{clase, confianza, evidencias}`, texto pasado antes por `pii_sanitize` | Siempre; si la confianza < 0,6 va a la cola de etiquetado |

- El escalón 3 es una función de servicio, no una conversación de agente. Los agentes se reservan para pasos con juicio y herramientas.
- **Aprendizaje activo**: la cola de etiquetado muestra primero los artefactos de menor confianza. DW-T1 la reparte con encargos de expediente a las personas de la campaña.
- **Puerta de calidad**: no se calculan hallazgos hasta que la precisión sobre un conjunto reservado sea ≥ 0,85 en `entregable` y `coordinacion`.

## Reconstrucción de procesos

1. **Casos**: componentes conexos del grafo por claves de correlación y enlaces, cortados por una ventana temporal configurable.
2. **Asociación**: cada caso se asocia al `org_process` oficial más parecido (puestos implicados, sistemas, vocabulario de pasos). Los grupos que no encajan se proponen como proceso `no_documentado`.
3. **Actividades**: los eventos se agrupan en actividades. DW-T2 les pone nombre de negocio una vez por grupo (p. ej. «Consulta de albarán por correo»), no evento a evento.
4. **Minería**: exportación XES y descubrimiento de variantes en `discovery-mining`.
5. **Conformidad**: alineamiento contra el grafo de `org_process_steps` (`next`). Detecta pasos saltados, pasos extra y pasos hechos fuera del sistema oficial.
6. **Métricas**: espera por transición, colas por puesto, handoffs entre unidades, bucles de retrabajo. Se escriben en `org_process_steps.medido`.
7. **Agregación mínima**: ninguna métrica se muestra por debajo de 5 actores distintos. Se agrega siempre a puesto o unidad.

## Digital workers de la unidad Transformación

Se cargan con un paquete (`paquetes/transformacion`) como los de sector. Cada uno tiene un responsable humano (regla 1 de CWM), normalmente el FDE o el responsable de transformación.

| Código | Nombre | Misión | Tools | Conocimiento |
|---|---|---|---|---|
| DW-T1 | Cartógrafo | Vigila la ingesta y la calidad del clasificador, y reparte el etiquetado | `discovery_estado_campana`, `discovery_calidad_clasificador`, `discovery_pedir_etiquetas` | `procesos/` lectura |
| DW-T2 | Analista de procesos | Nombra actividades, interpreta la minería, registra hallazgos y documenta el proceso real | `discovery_consultar_casos`, `discovery_variantes`, `discovery_metricas_proceso`, `discovery_muestra_artefactos`, `discovery_nombrar_actividades`, `discovery_registrar_hallazgo`, `org_proponer_proceso` | `procesos/` escritura |
| DW-T3 | Arquitecto de intervenciones | Convierte hallazgos en oportunidades y propuestas, eligiendo la intervención más barata | `discovery_consultar_hallazgos`, `catalogo_buscar`, `discovery_puntuar_oportunidad`, `transformacion_proponer` | `procesos/`, `metodologia/` lectura |
| DW-T4 | Evaluador | Reproduce casos históricos, mide la sombra y emite el veredicto | `evaluacion_replay`, `evaluacion_metricas_sombra`, `evaluacion_veredicto` | `procesos/` lectura |

**Orquestación:** cada campaña tiene un expediente propio (`origin_kind = "proceso"`, nuevo `origin_ref = campaign:<id>`). DW-T1 delega en DW-T2 por proceso. Como un expediente admite 25 encargos y 3 niveles, cada oportunidad abre **su propio expediente** para DW-T3 y DW-T4, enlazado con la campaña.

### Tools internas del módulo

Se registran como las de `case_tools.py`, con la misma clasificación de gobierno.

| Tool | Gobierno | Qué hace |
|---|---|---|
| `discovery_consultar_casos(proceso?, variante?, filtros)` | read | Casos con su secuencia de actividades y tiempos |
| `discovery_variantes(proceso)` | read | Variantes con frecuencia y lead time |
| `discovery_metricas_proceso(proceso)` | read | Métricas por paso y transición |
| `discovery_muestra_artefactos(clase, n)` | read | Muestra respetando `nivel_contenido` y `pii_sanitize` |
| `discovery_nombrar_actividades(grupo, nombre)` | write | Etiqueta de negocio para un grupo de eventos |
| `discovery_registrar_hallazgo(...)` | write | Crea un `discovery_finding` con evidencias |
| `org_proponer_proceso(...)` | write | Crea un `org_process` con `status = descubierto` |
| `catalogo_buscar(tipo, consulta)` | read | Busca agentes, skills, MCP y conocimiento existentes para no duplicar |
| `discovery_puntuar_oportunidad(...)` | write | Crea o actualiza una oportunidad con sus factores |
| `transformacion_proponer(payload)` | write | Crea una propuesta y valida el contrato |
| `evaluacion_replay(propuesta, n)` | write | Lanza `n` ejecuciones `dry_run` del borrador sobre casos históricos |
| `evaluacion_metricas_sombra(propuesta)` | read | Aceptación y correcciones en expedientes de sombra |
| `evaluacion_veredicto(propuesta, veredicto, nota)` | write | Registra el veredicto del Evaluador |

Ninguna tool del módulo es `external`. Los agentes del módulo nunca crean ni activan agentes: `transformacion_proponer` solo deja la propuesta pendiente, y el borrador lo crea el servicio cuando una persona aprueba.

## Contrato de propuesta

`transformation_proposals.payload`, validado con Pydantic (`schemas/transformacion.py`):

```yaml
intervencion: delegar            # abandonar · redisenar · automatizar · delegar · mantener
modo: nuevo                      # nuevo · ampliar (solo con delegar)
proceso: FAC-PROV                # org_processes.code
pasos: [recepcion, alta-jira]    # org_process_steps.key
hallazgos: [<finding_id>, ...]
justificacion: >
  El 100 % de las facturas entra por facturas@ y tarda 4 días en aparecer en Jira.
evidencia_casos: [<case_id>, ...]
autonomia: {hoy: 0, objetivo: 3}
kpis_base:     {alta_en_jira_p50: "4 d", toques_humanos: 9}
kpis_objetivo: {alta_en_jira_p50: "15 min", toques_humanos: 5}
riesgos: [Duplicados de factura, proveedor nuevo sin ficha]

agente:                          # solo con delegar · nuevo
  slug: triage-facturas
  name: Triage de facturas
  unidad: administracion
  responsable_puesto: ADM-02
  mission: Recibe facturas en facturas@, extrae los datos, detecta duplicados y abre el ticket FIN.
  reglas:
    - No aprueba ni paga.
    - Escala si el importe supera el umbral o el proveedor es nuevo.
  skills:
    existentes: [extraccion-pdf-factura]
    nuevas:
      - slug: alta-factura-jira
        flujo: [...]
        done_when: {...}
        required_tools: [jira_crear_issue]
        guardrails: [...]
  mcp_tools: [m365_correo_leer, m365_adjunto, jira_buscar, jira_crear_issue]
  knowledge_areas: {procesos/: read, administracion/: read}
  trigger_config:
    programadas: []
    correo: {buzon: facturas@, filtro: "tiene adjunto PDF"}
  checkpoint_config: {aprobacion: [importe > 3000]}

ampliacion:                      # solo con delegar · ampliar
  agente: <agent_id>
  cambios: {skills_añadir: [...], mcp_tools_añadir: [...], reglas_añadir: [...]}

casos_prueba: 200                # casos históricos para replay
```

Reglas que valida el servicio:

- `delegar` y `nuevo` exige `catalogo_buscar` previo en la traza del expediente, con su justificación de por qué no basta con ampliar.
- Toda tool de `mcp_tools` debe existir y estar clasificada. Si no lo está, la propuesta queda en `bloqueada: tool sin clasificar` hasta que una persona la clasifique.
- Si la propuesta necesita un servidor MCP nuevo, queda bloqueada hasta que el operador lo registre.
- Al calcular el ratio de honestidad DARA del proceso (10 % `redisenar` o `abandonar`), se cuentan también las propuestas pendientes, para que el Arquitecto no tienda a proponer solo `delegar`.

## Puertas y ciclo de vida

| Estado de la propuesta | Pasa con | Efecto en CWP |
|---|---|---|
| `propuesta` | DW-T3 la crea | Aparece en *Propuestas* y en «Pendiente de mí» del responsable |
| `aprobada` | Responsable o FDE aprueba | `abandonar`/`redisenar`: el paso queda marcado y el proceso pasa a `en_rediseno`. `delegar`: se crea el agente (`status=prototipo`, `enabled=false`) y las skills nuevas en `prototipo`. |
| `replay` | DW-T4 lanza `evaluacion_replay` | Ejecuciones `dry_run` (las tools `external` no se ejecutan) y comparación con lo que hizo la persona en cada caso |
| `sombra` | Responsable aprueba el veredicto de replay | Agente `enabled=true` en expedientes con `review_required=true`; `current_level = 2` en los pasos |
| `hitl` / `hotl` | Aceptación sostenida en sombra (umbral configurable, p. ej. ≥ 90 % en 50 casos) y aprobación humana | Interruptor «Sin revisión» existente; `current_level` sube. Las tools `external` siguen pidiendo aprobación. |
| `medida` | Ventana de medición cerrada | Delta de KPIs frente a `kpis_base` en la propuesta y en `org_process_steps.medido` |
| `descartada` | En cualquier puerta | Motivo obligatorio. Se guarda para que el Arquitecto no la vuelva a proponer. |

Si la medición posterior empeora un KPI más allá de un umbral, se crea un hallazgo `regresion` que vuelve a DW-T3.

## API

| Prefijo | Endpoints |
|---|---|
| `/api/descubrimiento/campanas` | CRUD, `POST /{id}/arrancar`, `/{id}/pausar`, `/{id}/estado` (fuentes, cursores, volúmenes, errores) |
| `/api/descubrimiento/etiquetado` | `GET cola`, `POST etiqueta`, `GET calidad` (precisión por clase) |
| `/api/descubrimiento/procesos` | Procesos con casos, `GET /{id}/variantes`, `/{id}/conformidad`, `/{id}/metricas`, `GET /casos/{id}` (línea temporal por carriles) |
| `/api/descubrimiento/hallazgos` | Lista, filtro por tipo y severidad |
| `/api/descubrimiento/oportunidades` | Ranking con factores |
| `/api/transformacion/propuestas` | Lista, detalle, `POST /{id}/aprobar`, `/{id}/descartar`, `/{id}/avanzar` (siguiente puerta), diff frente al agente existente si es `ampliar` |
| `/api/transformacion/impacto` | Antes/después por proceso y propuesta |

## Consola

Nueva sección de menú **Descubrimiento y Transformación**:

| Pantalla | Contenido |
|---|---|
| Campañas | Alta con fuentes, exclusiones, nivel de contenido y base legal; estado de ingesta |
| Etiquetado | Cola de aprendizaje activo y precisión por clase |
| Procesos reales | Línea temporal por carriles de un caso (como la del ejemplo de facturas), variantes, conformidad superpuesta al diagrama oficial de *Procesos* |
| Hallazgos | Cuellos, trabajo en la sombra, retrabajo y handoffs, con sus evidencias |
| Oportunidades | Ranking por puntuación con los cinco factores visibles |
| Propuestas | Ficha del contrato, diff si amplía un agente, botones de puerta |
| Impacto | Antes/después por paso y avance del gap CWM |

Permisos (patrón de `page_permissions`):

- `VIEW/EDIT_PAGE_DESCUBRIMIENTO`
- `VIEW/EDIT_PAGE_TRANSFORMACION`
- `DISCOVERY_CONTENT`: ver muestras de contenido
- `DISCOVERY_REIDENTIFY`: deshacer el seudónimo. No se asigna a ningún rol de sistema, y cada uso queda en `audit_events`.

## Privacidad y cumplimiento

- **Puerta legal** en el servicio de arranque de campaña (EIPD, aprobación, información a la plantilla y consulta a la representación legal cuando proceda).
- `nivel_contenido = metadatos` por defecto. Con M365 eso significa `Mail.ReadBasic.All`, que no da acceso a cuerpos ni adjuntos.
- Seudonimización en la ingesta, con la clave derivada de `CWP_SECRETS_KEY` por empresa.
- Agregación mínima de 5 actores y presentación por puesto o unidad.
- Exclusiones por defecto: buzones personales, etiquetas de sensibilidad, asuntos marcados como privado o confidencial.
- `pii_sanitize` antes de cualquier llamada al LLM. Modelo local por defecto.
- Retención por campaña con borrado programado. Auditoría de cada acceso a contenido.

## Plan de entrega

| Incremento | Alcance | Tests |
|---|---|---|
| 1 | Migración `024`, integración M365 y Jira, ingestores de metadatos, seudonimización, correlación, pantalla *Campañas* | `test_discovery_ingest.py`, `test_discovery_rls.py` (aislamiento entre empresas), `test_discovery_pseudonym.py` |
| 2 | Clasificador en tres escalones, reglas YAML, pantalla *Etiquetado*, puerta de calidad | `test_discovery_classify.py` con un conjunto etiquetado de ejemplo |
| 3 | Casos, minería, conformidad, hallazgos, DW-T1 y DW-T2, documentación en `procesos/`, pantallas *Procesos reales* y *Hallazgos* | `test_discovery_mining.py` con un log XES sintético |
| 4 | Oportunidades, DW-T3, contrato de propuesta, creación de borradores, pantallas *Oportunidades* y *Propuestas* | `test_transformation_proposals.py` (validación de contrato, deduplicación obligatoria, tools sin clasificar) |
| 5 | DW-T4, replay en `dry_run`, sombra, medición continua, pantalla *Impacto* | `test_transformation_evaluation.py` |

Piloto recomendado: un proceso administrativo (facturas de proveedor), un equipo y unos 10 buzones con consentimiento.

## Decisiones abiertas

- **pm4py** se distribuye con licencia copyleft. Hay que revisarla antes de la versión SaaS comercial, o aislarla en `discovery-mining` como servicio independiente, o sustituirla por una implementación propia del descubrimiento de variantes y del alineamiento, que son las únicas piezas necesarias.
- **Event store** en Postgres para pilotos. Para empresas grandes, valorar particionado mensual o un almacén columnar (DuckDB, ClickHouse) solo para eventos.
- **Teams** como fuente de coordinación (API protegida de Microsoft).
- **Jira Cloud o Data Center**: cambian la autenticación y la API del changelog.
- **Umbrales** de confianza, aceptación en sombra y regresión: empezar con los de este documento y ajustarlos con el piloto.

## Notas relacionadas
- [[SECURITY_MODEL]]
- [[multiempresa]]
- [[orquestacion]]
- [[spider]]
