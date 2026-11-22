---
id: SK-FICHA-AFILIACION
tipo: skill
nombre: Ficha de afiliación de una pieza
categoria: Afiliación
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-08]
mcp_requeridos: [MCP-AFILIADOS, MCP-MEDIA]
mcp_opcionales: [MCP-WORDPRESS, MCP-INVESTIGACION]
---

# SK-FICHA-AFILIACION · Ficha de afiliación de una pieza

## Descripción
Selecciona productos o servicios adecuados al lector y deja enlaces y divulgaciones listos para la redacción.

## Cuándo usarla
Cada pieza Planificado con datos.afiliacion = true.

## Entradas
- Pieza del backlog (pieza_ver)
- Programas activos
- Catálogo

## Procedimiento
1. Comprobar programas activos (af_programas).
2. Seleccionar 5-8 productos por perfiles o los servicios del destino.
3. Generar enlaces por canal (af_generar_enlace) y redirecciones /ir/.
4. Obtener divulgaciones por canal (af_divulgacion).
5. Guardar ficha-afiliacion.md y pasar a DW-03.

## Salidas
- ficha-afiliacion.md
- Artefacto en el lienzo de la conversación: `html` (dashboard interactivo) si el contenido son sobre todo datos o métricas; `markdown` u Office si es un documento formal.

## Validaciones y guardarraíles
- Recomendar por adecuación, no por comisión; para quién sí / no.
- Especificaciones con fuente oficial; sin precios de Amazon.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.
- Entrega el resultado como artefacto del lienzo: tipo `html` (documento autocontenido con los datos incrustados, gráficos interactivos con librerías por CDN — Chart.js, ECharts—, diseño limpio en español y responsive) cuando el contenido sea sobre todo datos o métricas — con datos en vivo mediante `await cwp.callTool('tool', args)` (tools concedidas/MCP) — y accionable como mini-aplicación, no solo visualización: KPIs + gráfico explicativo siempre (los KPIs filtran al pulsarlos y quedan marcados como filtro activo; al repulsar, quitan el filtro), navegación interna (filtros, búsqueda, vistas, detalle por fila), selección múltiple con checkboxes + acciones masivas («aprobar seleccionados», «rechazar todos»…) vía `cwp.callTool` sobre los marcados (lote en una llamada si la tool admite arrays), acciones por fila coherentes con su estado y respaldadas solo por tools concedidas reales, y `agente_mensajear` ({destino, mensaje, canal?, asunto?}) para avisar a otros agentes por el bus (las escrituras piden confirmación del usuario); `markdown` u Office cuando sea un documento formal a revisar o retocar.
- Calidad de documento: estructura clara (título, secciones, tablas si ayudan), redacción profesional, cifras siempre con fuente y periodo — nunca placeholders ni texto de relleno.

## MCP requeridos
- `MCP-AFILIADOS`
- `MCP-MEDIA`

## MCP opcionales (si el agente los tiene)
- `MCP-WORDPRESS`
- `MCP-INVESTIGACION`

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-08-gestor-afiliacion|DW-08-gestor-afiliacion]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-REDACTAR-ARTICULO-LARGO|SK-REDACTAR-ARTICULO-LARGO]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-ENLACES-AFILIADO|SK-ENLACES-AFILIADO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-FICHA-AFILIACION|SK-FICHA-AFILIACION]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-04-afiliacion-pieza|SOP-04-afiliacion-pieza]]
