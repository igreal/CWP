---
id: SK-GUION-VIDEO
tipo: skill
nombre: Guion del vídeo de 3 min y del short
categoria: Redacción
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-03]
mcp_requeridos: [MCP-MEDIA]
mcp_opcionales: []
---

# SK-GUION-VIDEO · Guion del vídeo de 3 min y del short

## Descripción
Resume el artículo en un guion de vídeo de ~3 minutos y otro de 30 segundos con sus escenas y locuciones.

## Cuándo usarla
Tras el artículo.

## Entradas
- Artículo
- KB-GUIA-ESTILO §Textos para vídeo

## Procedimiento
1. guion.md con estructura gancho-contexto-bloques-cierre.
2. escenas-youtube.json (12-20 escenas, texto ≤ 12 palabras) y escenas-short.json (4-6, ≤ 8 palabras).
3. locucion-youtube.txt (310-370 palabras) y locucion-short.txt (50-62): la voz lee ~1,9 palabras/s y el vídeo dura lo que dura la locución.

## Salidas
- Ficheros de guion, escenas y locución
- Artefacto en el lienzo de la conversación: `html` (dashboard interactivo) si el contenido son sobre todo datos o métricas; `markdown` u Office si es un documento formal.

## Validaciones y guardarraíles
- La locución no promete lo que el artículo no dice; divulgación verbal si hay patrocinio.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.
- Entrega el resultado como artefacto del lienzo: tipo `html` (documento autocontenido con los datos incrustados, gráficos interactivos con librerías por CDN — Chart.js, ECharts—, diseño limpio en español y responsive) cuando el contenido sea sobre todo datos o métricas — con datos en vivo mediante `await cwp.callTool('tool', args)` (tools concedidas/MCP) — y accionable como mini-aplicación, no solo visualización: KPIs + gráfico explicativo siempre (los KPIs filtran al pulsarlos y quedan marcados como filtro activo; al repulsar, quitan el filtro), navegación interna (filtros, búsqueda, vistas, detalle por fila), selección múltiple con checkboxes + acciones masivas («aprobar seleccionados», «rechazar todos»…) vía `cwp.callTool` sobre los marcados (lote en una llamada si la tool admite arrays), acciones por fila coherentes con su estado y respaldadas solo por tools concedidas reales, y `agente_mensajear` ({destino, mensaje, canal?, asunto?}) para avisar a otros agentes por el bus (las escrituras piden confirmación del usuario); `markdown` u Office cuando sea un documento formal a revisar o retocar.
- Calidad de documento: estructura clara (título, secciones, tablas si ayudan), redacción profesional, cifras siempre con fuente y periodo — nunca placeholders ni texto de relleno.

## MCP requeridos
- `MCP-MEDIA`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-03-redactor|DW-03-redactor]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-GUION-VIDEO|SK-GUION-VIDEO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-SHORT-VERTICAL|SK-SHORT-VERTICAL]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-TEXTOS-REDES|SK-TEXTOS-REDES]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-VIDEO-YOUTUBE|SK-VIDEO-YOUTUBE]]
