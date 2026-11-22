---
id: SK-METRICAS-DIARIAS
tipo: skill
nombre: Métricas diarias e histórico
categoria: Analítica
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-07]
mcp_requeridos: [MCP-ANALITICA, MCP-CONTENIDOS]
mcp_opcionales: [MCP-YOUTUBE, MCP-META, MCP-TIKTOK, MCP-AFILIADOS]
---

# SK-METRICAS-DIARIAS · Métricas diarias e histórico

## Descripción
Recoge las métricas de todas las plataformas y las guarda por pieza y canal.

## Cuándo usarla
Cada día (07:00).

## Entradas
- Piezas publicadas

## Procedimiento
1. GA4 y Search Console del blog.
2. YouTube Analytics.
3. Instagram y TikTok.
4. Clics e ingresos de afiliación.
5. Una métrica por pieza y canal (registro_guardar(tipo="metrica", clave="<día>|<código>|<canal>")).

## Salidas
- Histórico diario
- Artefacto en el lienzo de la conversación: `html` (dashboard interactivo) si el contenido son sobre todo datos o métricas; `markdown` u Office si es un documento formal.

## Validaciones y guardarraíles
- Indicar el retraso de Search Console.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.
- Entrega el resultado como artefacto del lienzo: tipo `html` (documento autocontenido con los datos incrustados, gráficos interactivos con librerías por CDN — Chart.js, ECharts—, diseño limpio en español y responsive) cuando el contenido sea sobre todo datos o métricas — con datos en vivo mediante `await cwp.callTool('tool', args)` (tools concedidas/MCP) — y accionable como mini-aplicación, no solo visualización: KPIs + gráfico explicativo siempre (los KPIs filtran al pulsarlos y quedan marcados como filtro activo; al repulsar, quitan el filtro), navegación interna (filtros, búsqueda, vistas, detalle por fila), selección múltiple con checkboxes + acciones masivas («aprobar seleccionados», «rechazar todos»…) vía `cwp.callTool` sobre los marcados (lote en una llamada si la tool admite arrays), acciones por fila coherentes con su estado y respaldadas solo por tools concedidas reales, y `agente_mensajear` ({destino, mensaje, canal?, asunto?}) para avisar a otros agentes por el bus (las escrituras piden confirmación del usuario); `markdown` u Office cuando sea un documento formal a revisar o retocar.
- Calidad de documento: estructura clara (título, secciones, tablas si ayudan), redacción profesional, cifras siempre con fuente y periodo — nunca placeholders ni texto de relleno.

## MCP requeridos
- `MCP-ANALITICA`
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)
- `MCP-YOUTUBE`
- `MCP-META`
- `MCP-TIKTOK`
- `MCP-AFILIADOS`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-07-responsable-analitica|DW-07-responsable-analitica]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-CONCLUSIONES|SK-CONCLUSIONES]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INFORME-RENDIMIENTO|SK-INFORME-RENDIMIENTO]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-07-responsable-analitica|DW-07-responsable-analitica]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-METRICAS-DIARIAS|SK-METRICAS-DIARIAS]]
