---
id: SK-PROPUESTA-COMERCIAL
tipo: skill
nombre: Propuesta comercial y media kit
categoria: Alianzas
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-09]
mcp_requeridos: [MCP-DOCS]
mcp_opcionales: [MCP-GMAIL, MCP-ANALITICA, MCP-YOUTUBE, MCP-META]
---

# SK-PROPUESTA-COMERCIAL · Propuesta comercial y media kit

## Descripción
Prepara un media kit o propuesta con datos reales de audiencia.

## Cuándo usarla
A petición de HUM-05.

## Entradas
- Datos de audiencia
- Formatos y condiciones de HUM-05

## Procedimiento
1. Recoger audiencia (GA4, YouTube, Instagram) con fecha.
2. docs_crear con la estructura del media kit.
3. docs_exportar_pdf.
4. Avisar a HUM-05.

## Salidas
- Documento y PDF
- Artefacto en el lienzo de la conversación: `html` (dashboard interactivo) si el contenido son sobre todo datos o métricas; `markdown` u Office si es un documento formal.

## Validaciones y guardarraíles
- Sin prometer resultados; precios solo los que fije HUM-05.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.
- Entrega el resultado como artefacto del lienzo: tipo `html` (documento autocontenido con los datos incrustados, gráficos interactivos con librerías por CDN — Chart.js, ECharts—, diseño limpio en español y responsive) cuando el contenido sea sobre todo datos o métricas — con datos en vivo mediante `await cwp.callTool('tool', args)` (tools concedidas/MCP) — y accionable como mini-aplicación, no solo visualización: KPIs + gráfico explicativo siempre (los KPIs filtran al pulsarlos y quedan marcados como filtro activo; al repulsar, quitan el filtro), navegación interna (filtros, búsqueda, vistas, detalle por fila), selección múltiple con checkboxes + acciones masivas («aprobar seleccionados», «rechazar todos»…) vía `cwp.callTool` sobre los marcados (lote en una llamada si la tool admite arrays), acciones por fila coherentes con su estado y respaldadas solo por tools concedidas reales, y `agente_mensajear` ({destino, mensaje, canal?, asunto?}) para avisar a otros agentes por el bus (las escrituras piden confirmación del usuario); `markdown` u Office cuando sea un documento formal a revisar o retocar.
- Calidad de documento: estructura clara (título, secciones, tablas si ayudan), redacción profesional, cifras siempre con fuente y periodo — nunca placeholders ni texto de relleno.

## MCP requeridos
- `MCP-DOCS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`
- `MCP-ANALITICA`
- `MCP-YOUTUBE`
- `MCP-META`

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-09-alianzas-patrocinios|DW-09-alianzas-patrocinios]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
- [[SK-COMUNICADO-VECINOS]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-09-alianzas-patrocinios|DW-09-alianzas-patrocinios]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROPUESTA-COMERCIAL|SK-PROPUESTA-COMERCIAL]]
- [[SK-MEDIA-KIT]]
