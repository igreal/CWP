---
id: SK-REDACTAR-ARTICULO-LARGO
tipo: skill
nombre: Redactar el artículo largo en WordPress
categoria: Redacción
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-03]
mcp_requeridos: [MCP-WORDPRESS, MCP-MEDIA]
mcp_opcionales: [MCP-INVESTIGACION, MCP-AFILIADOS]
---

# SK-REDACTAR-ARTICULO-LARGO · Redactar el artículo largo en WordPress

## Descripción
Escribe el artículo de la pieza según su tipo y lo deja en borrador en WordPress y en HTML en la carpeta.

## Cuándo usarla
Cada pieza Planificado asignada a DW-03.

## Entradas
- Pieza del backlog (pieza_ver)
- Ficha de afiliación
- KB-TIPOS-PIEZA
- KB-GUIA-ESTILO

## Procedimiento
1. Documentarse con fuentes oficiales y enlazado interno.
2. Pedir verificación a DW-11 de lo dudoso.
3. Escribir el HTML con la estructura del tipo, aviso de afiliación y marcador <!-- IMAGEN_CENTRAL -->.
4. wp_crear_borrador y corregir los avisos.
5. Actualizar la pieza (pieza_actualizar: datos.wp_id, datos.url_borrador).

## Salidas
- Entrada en borrador y articulo.html
- Artefacto en el lienzo de la conversación: `html` (dashboard interactivo) si el contenido son sobre todo datos o métricas; `markdown` u Office si es un documento formal.

## Validaciones y guardarraíles
- Solo hechos con fuente; sin pruebas inventadas.
- ≥ 1.500 palabras (comparativas ≥ 2.000).
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.
- Entrega el resultado como artefacto del lienzo: tipo `html` (documento autocontenido con los datos incrustados, gráficos interactivos con librerías por CDN — Chart.js, ECharts—, diseño limpio en español y responsive) cuando el contenido sea sobre todo datos o métricas — con datos en vivo mediante `await cwp.callTool('tool', args)` (tools concedidas/MCP) — y accionable como mini-aplicación, no solo visualización: KPIs + gráfico explicativo siempre (los KPIs filtran al pulsarlos y quedan marcados como filtro activo; al repulsar, quitan el filtro), navegación interna (filtros, búsqueda, vistas, detalle por fila), selección múltiple con checkboxes + acciones masivas («aprobar seleccionados», «rechazar todos»…) vía `cwp.callTool` sobre los marcados (lote en una llamada si la tool admite arrays), acciones por fila coherentes con su estado y respaldadas solo por tools concedidas reales, y `agente_mensajear` ({destino, mensaje, canal?, asunto?}) para avisar a otros agentes por el bus (las escrituras piden confirmación del usuario); `markdown` u Office cuando sea un documento formal a revisar o retocar.
- Calidad de documento: estructura clara (título, secciones, tablas si ayudan), redacción profesional, cifras siempre con fuente y periodo — nunca placeholders ni texto de relleno.

## MCP requeridos
- `MCP-WORDPRESS`
- `MCP-MEDIA`

## MCP opcionales (si el agente los tiene)
- `MCP-INVESTIGACION`
- `MCP-AFILIADOS`

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-03-redactor|DW-03-redactor]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-FICHA-AFILIACION|SK-FICHA-AFILIACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
- [[paquetes/2bajocero/kit-base/paquete/05-procedimientos/SOP-05-redaccion|SOP-05-redaccion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REDACTAR-ARTICULO-LARGO|SK-REDACTAR-ARTICULO-LARGO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-TEXTOS-REDES|SK-TEXTOS-REDES]]
