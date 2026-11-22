---
id: SK-REVISION-CALIDAD
tipo: skill
nombre: Revisión de calidad de la pieza
categoria: Calidad
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-CONTENIDOS, MCP-MEDIA, MCP-WORDPRESS]
mcp_opcionales: [MCP-AFILIADOS]
---

# SK-REVISION-CALIDAD · Revisión de calidad de la pieza

## Descripción
Comprueba ortografía, estilo, estructura, SEO, formatos y sentido de marca.

## Cuándo usarla
Cada pieza Pendiente de Revisión.

## Entradas
- Carpeta completa
- Entrada de WordPress

## Procedimiento
1. Comprobar que existen todos los entregables y sus formatos (media_info).
2. Leer artículo, guion y textos de redes.
3. Aplicar KB-GUIA-ESTILO, KB-TIPOS-PIEZA y KB-GUIA-VISUAL.
4. Anotar OK/KO con la frase exacta en revision.md.

## Salidas
- revision.md
- Artefacto en el lienzo de la conversación: `html` (dashboard interactivo) si el contenido son sobre todo datos o métricas; `markdown` u Office si es un documento formal.

## Validaciones y guardarraíles
- Instrucciones accionables para cada KO.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.
- Entrega el resultado como artefacto del lienzo: tipo `html` (documento autocontenido con los datos incrustados, gráficos interactivos con librerías por CDN — Chart.js, ECharts—, diseño limpio en español y responsive) cuando el contenido sea sobre todo datos o métricas — con datos en vivo mediante `await cwp.callTool('tool', args)` (tools concedidas/MCP) — y accionable como mini-aplicación, no solo visualización: KPIs + gráfico explicativo siempre (los KPIs filtran al pulsarlos y quedan marcados como filtro activo; al repulsar, quitan el filtro), navegación interna (filtros, búsqueda, vistas, detalle por fila), selección múltiple con checkboxes + acciones masivas («aprobar seleccionados», «rechazar todos»…) vía `cwp.callTool` sobre los marcados (lote en una llamada si la tool admite arrays), acciones por fila coherentes con su estado y respaldadas solo por tools concedidas reales, y `agente_mensajear` ({destino, mensaje, canal?, asunto?}) para avisar a otros agentes por el bus (las escrituras piden confirmación del usuario); `markdown` u Office cuando sea un documento formal a revisar o retocar.
- Calidad de documento: estructura clara (título, secciones, tablas si ayudan), redacción profesional, cifras siempre con fuente y periodo — nunca placeholders ni texto de relleno.

## MCP requeridos
- `MCP-CONTENIDOS`
- `MCP-MEDIA`
- `MCP-WORDPRESS`

## MCP opcionales (si el agente los tiene)
- `MCP-AFILIADOS`

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-DEVOLVER-PIEZA|SK-DEVOLVER-PIEZA]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REDACTAR-ARTICULO-LARGO|SK-REDACTAR-ARTICULO-LARGO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REVISION-CALIDAD|SK-REVISION-CALIDAD]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REVISION-CUMPLIMIENTO|SK-REVISION-CUMPLIMIENTO]]
