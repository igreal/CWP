# CWP 3.x Spider · guía técnica y de operación

Spider es la araña de CWP: lee los sistemas de la empresa, reconstruye los **procesos reales**, los compara
con el mapa oficial (Organización → Procesos), detecta cuellos de botella y trabajo en la sombra, y propone
intervenciones que una persona aprueba puerta a puerta. Diseño de referencia:
[`descubrimiento-transformacion.md`](descubrimiento-transformacion.md).

## 3.1 · Mac con IA en la nube

Spider no cambia; cambia de dónde sale el LLM. Con `LLM_PROVIDER=cloud` (lo fija `docker-compose.mac.yml`)
el clasificador (escalón 3) y el replay usan el modelo por defecto en la nube (`gemini:gemini-3.1-flash-lite`)
y, si falla con 429/5xx, el de reserva (`qwen:qwen3.8-flash`). Despliegue y costes:
[`mac-nube.md`](mac-nube.md).

## Qué hay en esta versión

| Pieza | Ubicación |
|---|---|
| Modelos y migración (15 tablas con RLS, columnas `org_processes.discovered_campaign_id` y `org_process_steps.medido`) | `backend/app/models/discovery.py`, `backend/alembic/versions/024_spider.py` |
| Fuentes: Microsoft 365 (correo y SharePoint/OneDrive vía Graph), Jira (Cloud y Data Center), carpetas de red, Gmail y demostración | `backend/app/services/discovery/sources/` |
| Ingesta: exclusiones, ruido, seudónimos (HMAC por empresa, correo cifrado), claves de correlación, enlaces | `services/discovery/ingest.py` |
| Clasificador en tres escalones (reglas YAML → regresión logística propia → LLM local) con puerta de calidad | `services/discovery/classify.py` |
| Minería sin dependencias copyleft: casos, anclaje temporal de herramientas paralelas, actividades, variantes, conformidad, esperas, colas, calendario | `services/discovery/mining.py` |
| Hallazgos, oportunidades puntuadas, documentación del proceso real (Memory Crystal), procesos descubiertos | `findings.py`, `opportunities.py`, `documents.py` |
| Propuestas: contrato validado, deduplicación contra el catálogo, puertas, agentes borrador, replay, sombra, impacto y regresiones | `proposals.py`, `evaluation.py` |
| Unidad de Transformación (DW-T1 Cartógrafo, DW-T2 Analista, DW-T3 Arquitecto, DW-T4 Evaluador) y sus 21 herramientas internas | `unit.py`, `tools.py` |
| API `/api/descubrimiento` y `/api/transformacion` | `backend/app/api/discovery.py` |
| Consola: menú **Transformación → Descubrimiento / Propuestas** | `frontend/src/pages/DescubrimientoPage.tsx`, `TransformacionPage.tsx` |
| Conectores MCP para los agentes generados: `mcp-m365` (8114) y `mcp-jira` (8115) | `mcp-servers/servers/m365_server.py`, `jira_server.py` |
| Tests: servicio (14), API completa (1 recorrido de más de 50 llamadas), frontend | `backend/tests/test_spider*.py`, `frontend/src/services/spiderApi.test.ts` |

## Arranque de pruebas en el ZGX

```bash
cd ~/Documentos/CWP_3.0
./cwp.sh pruebas        # proyecto Docker cwp30: consola :5181, API :8005, Postgres :5435, Redis :6387
./cwp.sh test-spider    # tests de Spider dentro del contenedor
./cwp.sh test           # suite completa del backend
```

`./cwp.sh pruebas` monta el código del backend (recarga en caliente) y siembra la **campaña de demostración**:
una empresa ficticia de facturas de proveedor con 160 facturas, 30 altas de proveedor no documentadas, ruido
y correos privados. En la consola: *Transformación → Descubrimiento*.

## Recorrido de la demostración

1. **Resumen**: ~1.500 artefactos, ~2.300 eventos, 5 correos privados excluidos, clasificación por clase.
2. **Etiquetado**: 40 etiquetas simuladas, precisión 100 % → supera la puerta de calidad.
3. **Procesos reales → FAC-PROV**: ajuste al oficial 0,89; la validación se hace fuera de Jira en el ~70 % de
   los casos, la aprobación en el ~60 %; «Contabilización» se omite en ~20 %; Jira conoce el caso con una
   mediana de 3 días de retraso. Pulsa un caso para ver su línea temporal por sistemas.
4. **Hallazgos**: registro tardío, dos pasos fuera del sistema, paso omitido, registro paralelo (Excel de
   control, anclado por tiempo y persona), proceso no documentado (altas de proveedor), retrabajo y la espera
   de la remesa de pagos reconocida como **estructural** (martes 10:00), que no genera oportunidad.
5. **Propuestas**: la mejor oportunidad es el *triage de entrada* (delegar). Al aprobarla se crea el agente
   «Triage de facturas» desactivado, con su skill nueva y las tools de `mcp-m365` y `mcp-jira`. Siguientes
   puertas: replay (LLM local sobre casos históricos), sombra (expedientes con revisión), HITL, HOTL.
6. **Impacto**: la demo trae casos «mejorados» en los últimos 20 días; al activar la sombra, el despliegue se
   fecha al inicio de esa ventana y «Medir ahora» enseña el antes y el después.

## Conectar sistemas reales

*Descubrimiento → Integraciones* (credenciales cifradas con `CWP_SECRETS_KEY`; nunca se devuelven):

| Sistema | Registro / permisos |
|---|---|
| Microsoft 365 | Aplicación en Entra ID con permisos de **aplicación**: `Mail.ReadBasic.All` (metadatos sin cuerpo ni adjuntos), `Sites.Selected` (conceder cada sitio). Para nivel muestra/contenido: `Mail.Read` limitado con Application Access Policy al grupo del piloto. |
| Jira Cloud | Email + API token de una cuenta de servicio con lectura de los proyectos. |
| Jira Data Center | Token personal (PAT). |
| Carpetas | Montar en `./datos/spider` (solo lectura); la fuente indica la subcarpeta y los patrones. |
| Gmail | Usa la conexión de Google de la empresa (Empresa → Integraciones). |

Una campaña no arranca sin **referencia de EIPD, aprobador e información a la plantilla**. Exclusiones por
defecto: asuntos privados (baja, nómina, médico, personal, confidencial), etiquetas de sensibilidad
«confidencial/privado/personal», más los buzones y rutas que se indiquen.

## Privacidad

- Event store sin contenido; muestras de texto solo con nivel ≥ muestra, en `LOCAL_STORAGE_ROOT/spider/t/<empresa>/`.
- Actores seudonimizados (`A-0042`); correo y nombre cifrados en `discovery_actor_keys`.
- `DISCOVERY_REIDENTIFY` y `DISCOVERY_CONTENT` no los tiene ningún rol de sistema; cada uso queda en auditoría.
- Colas por puesto visibles solo con ≥ `SPIDER_MIN_ACTORS` (5) personas distintas.
- Retención por campaña (`retencion_dias`): el ticker borra eventos, artefactos huérfanos y muestras.
- LLM local por defecto; presupuesto de tokens por campaña.

## Agentes de la unidad de Transformación

Se instalan desde *Descubrimiento → Instalar los digital workers*. Trabajan por expedientes: cuando una
campaña tiene análisis nuevo, se abre un expediente para **DW-T2 Analista** (si `orquestar_agentes` está
activo en la campaña), que documenta, nombra actividades, registra hallazgos y encarga a **DW-T3 Arquitecto**
las oportunidades. El Arquitecto debe llamar a `catalogo_buscar` antes de proponer un agente nuevo; la
propuesta queda pendiente de una persona. **DW-T4 Evaluador** lanza replays y emite veredictos; no avanza
puertas.

## API

| Método y ruta | Uso |
|---|---|
| `GET /api/descubrimiento/resumen` · `/campanas` · `/campanas/{id}` | Estado |
| `POST /campanas` · `PATCH` · `DELETE` · `/fuentes` · `/fuentes/{id}/probar` | Configuración |
| `POST /campanas/{id}/arrancar` · `/pausar` · `/cerrar` · `/ejecutar` | Ciclo |
| `GET /campanas/{id}/etiquetado` · `POST /etiquetas` · `/reentrenar` · `GET /calidad` · `GET/PUT /reglas` | Clasificador |
| `GET /campanas/{id}/procesos/{clave}` · `/casos` · `GET /casos/{id}` · `/actividades` · `/hallazgos` · `/xes` | Análisis |
| `POST /campanas/{id}/documentar` · `/procesos-descubiertos` | Conocimiento y mapa |
| `GET/PUT/DELETE /integraciones/{m365|jira}` · `GET/POST /unidad` · `POST /demo` | Plataforma |
| `GET /api/transformacion/oportunidades` · `/oportunidades/{id}/borrador` · `/catalogo` | Oportunidades |
| `POST /propuestas` · `PUT` · `/aprobar` · `/avanzar` · `/descartar` · `/replay` · `/sombra` · `/medir` · `GET /impacto` | Propuestas |

## Limitaciones conocidas

- Teams (chats y canales) no se lee todavía (requiere API protegida de Microsoft).
- El replay mide criterio sobre metadatos, no ejecución de herramientas.
- El anclaje temporal de herramientas paralelas es una inferencia (±60 min de la misma persona o hasta 3 h
  después de recibir un mensaje del caso); se marca como tal en la línea temporal.
- Para volúmenes grandes, valorar particionar `discovery_events` por mes.

## Notas relacionadas
- [[SECURITY_MODEL]]
- [[descubrimiento-transformacion]]
- [[mac-nube]]
- [[mensajeria]]
