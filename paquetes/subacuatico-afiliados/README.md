# Kit de carga · Subacuático (medio de buceo con afiliación) · CWP 3.2

Empresa híbrida que ejecuta el **proceso de publicación de Subacuático** (Obsidian: *01 Proceso de Publicación de Subacuatico*) con 7 puestos humanos y 12 Digital Workers que se coordinan por el **bus de mensajería de CWP 3.2**, y monetiza con afiliación de equipo de buceo y de viajes.

| Contenido | Cantidad |
|---|---|
| Puestos humanos (HUM-01 … HUM-07) | 7 (todos los internos cubiertos por Israel al arrancar) |
| Digital Workers (DW-00 … DW-11) | 12 |
| Skills | 37 |
| Conectores MCP (con tools clasificadas) | 11 (8 nuevos: WordPress, YouTube, Instagram, TikTok, Analítica, Afiliados, Medios, Investigación) |
| Canales del bus | 7 (`compromisos-marca` con aprobación humana) |
| Procedimientos (SOP) | 11 |
| Tareas programadas | 18 (desactivadas) |

## Carga (Mac)

```bash
./cwp-mac.sh up                                              # construye y arranca CWP + conectores
./cwp-mac.sh cargar paquetes/subacuatico-afiliados plan      # qué se carga
./cwp-mac.sh cargar paquetes/subacuatico-afiliados ensayo    # carga y revierte
./cwp-mac.sh cargar paquetes/subacuatico-afiliados           # copia + sustitución (escribe ORG-SUBACUATICO)
./cwp-mac.sh subacuatico-estado                              # credenciales y modo de publicación
```

Credenciales y primeros pasos: `paquete/07-implantacion/01-puesta-en-marcha.md`. Fases de autonomía: `paquete/07-implantacion/02-hoja-de-ruta.md`. Guía técnica de los conectores: `docs/subacuatico.md`.

## Mapa del proceso

| Fase | Agente | Humano |
|---|---|---|
| 1. Backlog ≥ 10 días (Borrador/Pendiente) | DW-01 Director Creativo | HUM-02 |
| 2. Planificación fecha/hora/canal (Planificado) | DW-02 Responsable de Planificación | HUM-04 |
| 2 bis. Compromisos de marca | DW-09 Alianzas y Patrocinios | HUM-05 aprueba |
| 3. Ficha de afiliación | DW-08 Gestor de Afiliación | HUM-05 |
| 3. Artículo largo (WordPress + HTML) | DW-03 Redactor | HUM-02 |
| 3. Portada, central, miniaturas, vídeo 3 min, short 30 s (Pendiente de Revisión) | DW-04 Diseñador de Vídeo | HUM-02 |
| 4. Revisión (Revisado / Devuelto) | DW-05 Responsable de Calidad + DW-11 Verificador | HUM-03 |
| 5. Programación en cada plataforma (Publicado) | DW-06 Responsable de Publicación | **HUM-04 aprueba cada pieza** |
| 6. Métricas, histórico y conclusiones | DW-07 Responsable de Analítica Web | HUM-06 |
| Comunidad | DW-10 Comunidad | HUM-04 |
| Flujo y bloqueos | DW-00 Coordinador de Redacción | HUM-02 |

## Procesos en vivo (Consola › Procesos › «En vivo»)

Cada paso de los SOP declara sus **skills** (columna `Skill` de la tabla de pasos) y el mapa
muestra, por paso: agente, skills (marca *no concedida* si el agente no la tiene), herramientas,
y su estado de ejecución — **bloqueado › en ejecución › pendiente › hecho** — con contadores de
tareas ejecutadas / en ejecución / pendientes / bloqueadas y la lista de bloqueos.

Fuentes del estado (`GET /org/processes/{id}/live?dias=7`):

- **Seguimiento** (frontmatter `seguimiento` del [[SOP-01]]): lee `BacklogSubacuatico` con
  `mcp-sheets · sheets_consultar` (caché 60 s; «Actualizar» fuerza lectura). Cada fila se coloca
  en un paso por `Estado` → pasos candidatos, desempatando con `Responsable actual` (DW-xx/HUM-xx).
  `Devuelto` = retrabajo (bloqueo); sin cambios > `bloqueo_horas` (48 h) = bloqueada.
- **Actividad CWP** (ventana de 7 días): ciclos, aprobaciones pendientes, mensajes del bus
  retenidos/pendientes, avisos, consultas, errores de programadas y expedientes. Las referencias
  `SUB-AAAA-NNNN` en títulos/resúmenes vinculan el trabajo con la pieza.
- Los pasos humanos (HUM-xx) muestran las esperas de los agentes que supervisan.

Sin `seguimiento`, las piezas se deducen solo de las referencias en la actividad.
El refresco es automático cada 15 s (pausable). La URL `?vista=vivo` abre directamente el modo.

## Guardarraíles técnicos

- `SUBACUATICO_MODO_PUBLICACION=privado` (por defecto): WordPress en borrador, YouTube privado, Instagram retenido, TikTok SELF_ONLY.
- Los conectores rechazan pies de foto y descripciones sin divulgación cuando la pieza tiene afiliación, patrocinio o IA.
- Solo DW-06 tiene tools de publicación; `gmail_enviar` no se concede a nadie; las tools no borran.

## Notas relacionadas
- [[plan-2bajocero]]
- [[subacuatico]]
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-01-proceso-publicacion|SOP-01-proceso-publicacion]]
