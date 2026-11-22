---
id: SK-PARTE-PRODUCCION
tipo: skill
nombre: Parte diario de producción
categoria: Coordinación
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-00]
mcp_requeridos: [MCP-CONTENIDOS]
mcp_opcionales: [MCP-META, MCP-TIKTOK]
---

# SK-PARTE-PRODUCCION · Parte diario de producción

## Descripción
Resume el estado del flujo de publicación, los riesgos de retraso y los atascos.

## Cuándo usarla
Cada mañana (08:45) y a petición.

## Entradas
- Backlog (backlog_resumen, backlog_listar)
- Colas de Instagram y TikTok
- KB-KPIS

## Procedimiento
1. backlog_resumen: piezas por estado, días planificados, ideas en reserva, huecos y atascadas.
2. Listar piezas que se publican en ≤ 72 h y no están Revisado.
3. Listar atascos (> 24 h sin cambio) con su responsable.
4. Revisar colas con error o retenidas.
5. Redactar el parte (Urgente · Riesgo · Atascos · Números) y enviarlo a HUM-02.

## Salidas
- Parte en Markdown en Mi inbox de HUM-02
- Artefacto en el lienzo de la conversación: `html` (dashboard interactivo) si el contenido son sobre todo datos o métricas; `markdown` u Office si es un documento formal.

## Validaciones y guardarraíles
- Solo datos del backlog y las colas; nada estimado sin decirlo.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.
- Entrega el resultado como artefacto del lienzo: tipo `html` (documento autocontenido con los datos incrustados, gráficos interactivos con librerías por CDN — Chart.js, ECharts—, diseño limpio en español y responsive) cuando el contenido sea sobre todo datos o métricas — con datos en vivo mediante `await cwp.callTool('tool', args)` (tools concedidas/MCP) — y accionable como mini-aplicación, no solo visualización: KPIs + gráfico explicativo siempre (los KPIs filtran al pulsarlos y quedan marcados como filtro activo; al repulsar, quitan el filtro), navegación interna (filtros, búsqueda, vistas, detalle por fila), selección múltiple con checkboxes + acciones masivas («aprobar seleccionados», «rechazar todos»…) vía `cwp.callTool` sobre los marcados (lote en una llamada si la tool admite arrays), acciones por fila coherentes con su estado y respaldadas solo por tools concedidas reales, y `agente_mensajear` ({destino, mensaje, canal?, asunto?}) para avisar a otros agentes por el bus (las escrituras piden confirmación del usuario); `markdown` u Office cuando sea un documento formal a revisar o retocar.
- Calidad de documento: estructura clara (título, secciones, tablas si ayudan), redacción profesional, cifras siempre con fuente y periodo — nunca placeholders ni texto de relleno.

## MCP requeridos
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)
- `MCP-META`
- `MCP-TIKTOK`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-00-coordinador-redaccion|DW-00-coordinador-redaccion]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-METRICAS-DIARIAS|SK-METRICAS-DIARIAS]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/fincas/paquete/02-skills/SK-PARTE-DIARIO|SK-PARTE-DIARIO]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-00-coordinador-redaccion|DW-00-coordinador-redaccion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PARTE-PRODUCCION|SK-PARTE-PRODUCCION]]
