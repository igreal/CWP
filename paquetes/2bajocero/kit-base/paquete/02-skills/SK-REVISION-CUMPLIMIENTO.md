---
id: SK-REVISION-CUMPLIMIENTO
tipo: skill
nombre: Revisión de cumplimiento normativo, de plataformas y copyright
categoria: Calidad
version: 2.0.0
estado: publicado
riesgo: alto
usada_por: [DW-05]
mcp_requeridos: [MCP-MEDIA]
mcp_opcionales: [MCP-AFILIADOS, MCP-INVESTIGACION]
---

# SK-REVISION-CUMPLIMIENTO · Revisión de cumplimiento normativo, de plataformas y copyright

## Descripción
Verifica divulgaciones, reglas de los programas, normas de plataformas, seguridad y derechos.

## Cuándo usarla
Cada pieza Pendiente de Revisión.

## Entradas
- KB-NORMATIVA-PUBLICIDAD
- KB-SEGURIDAD-ETICA
- ia.json
- creditos.json

## Procedimiento
1. Divulgación en cada canal y en su lugar.
2. Reglas de Amazon y de los programas usados.
3. Seguridad, cumplimiento y criterios éticos del vertical en textos y prompts.
4. Derechos: créditos, licencias, música, marcas.
5. Veredicto de DW-11 en los tipos que lo exigen.

## Salidas
- Apartado de cumplimiento en revision.md
- Artefacto en el lienzo de la conversación: `html` (dashboard interactivo) si el contenido son sobre todo datos o métricas; `markdown` u Office si es un documento formal.

## Validaciones y guardarraíles
- Línea roja → veto y aviso a HUM-03.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.
- Entrega el resultado como artefacto del lienzo: tipo `html` (documento autocontenido con los datos incrustados, gráficos interactivos con librerías por CDN — Chart.js, ECharts—, diseño limpio en español y responsive) cuando el contenido sea sobre todo datos o métricas — con datos en vivo mediante `await cwp.callTool('tool', args)` (tools concedidas/MCP) — y accionable como mini-aplicación, no solo visualización: KPIs + gráfico explicativo siempre (los KPIs filtran al pulsarlos y quedan marcados como filtro activo; al repulsar, quitan el filtro), navegación interna (filtros, búsqueda, vistas, detalle por fila), selección múltiple con checkboxes + acciones masivas («aprobar seleccionados», «rechazar todos»…) vía `cwp.callTool` sobre los marcados (lote en una llamada si la tool admite arrays), acciones por fila coherentes con su estado y respaldadas solo por tools concedidas reales, y `agente_mensajear` ({destino, mensaje, canal?, asunto?}) para avisar a otros agentes por el bus (las escrituras piden confirmación del usuario); `markdown` u Office cuando sea un documento formal a revisar o retocar.
- Calidad de documento: estructura clara (título, secciones, tablas si ayudan), redacción profesional, cifras siempre con fuente y periodo — nunca placeholders ni texto de relleno.

## MCP requeridos
- `MCP-MEDIA`

## MCP opcionales (si el agente los tiene)
- `MCP-AFILIADOS`
- `MCP-INVESTIGACION`

## Nivel de riesgo
Alto: efecto público, legal o económico inmediato; requiere aprobación humana.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[SK-VERIFICAR-SEGURIDAD-CONTENIDO]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REVISION-CALIDAD|SK-REVISION-CALIDAD]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REVISION-CUMPLIMIENTO|SK-REVISION-CUMPLIMIENTO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-VERIFICAR-SEGURIDAD-BUCEO|SK-VERIFICAR-SEGURIDAD-BUCEO]]
