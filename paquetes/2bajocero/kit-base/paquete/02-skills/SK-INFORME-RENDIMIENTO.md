---
id: SK-INFORME-RENDIMIENTO
tipo: skill
nombre: Informe semanal y mensual
categoria: Analítica
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-07]
mcp_requeridos: [MCP-ANALITICA, MCP-AFILIADOS]
mcp_opcionales: [MCP-YOUTUBE, MCP-META, MCP-TIKTOK, MCP-CONTENIDOS]
---

# SK-INFORME-RENDIMIENTO · Informe semanal y mensual

## Descripción
Informe para la dirección: audiencia, ingresos, piezas destacadas y recomendaciones.

## Cuándo usarla
Lunes (semanal) y día 4 (mensual).

## Entradas
- Histórico
- Ingresos

## Procedimiento
1. Top y bottom 5 por canal.
2. EPC y RPM por tipo de pieza.
3. Franjas horarias por canal.
4. Avance frente a KB-KPIS.
5. 3 recomendaciones.

## Salidas
- Informe en Mi inbox de HUM-01 y HUM-02
- Artefacto en el lienzo de la conversación: `html` (dashboard interactivo) si el contenido son sobre todo datos o métricas; `markdown` u Office si es un documento formal.

## Validaciones y guardarraíles
- Cifras con su fuente y periodo.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.
- Entrega el resultado como artefacto del lienzo: tipo `html` (documento autocontenido con los datos incrustados, gráficos interactivos con librerías por CDN — Chart.js, ECharts—, diseño limpio en español y responsive) cuando el contenido sea sobre todo datos o métricas — con datos en vivo mediante `await cwp.callTool('tool', args)` (tools concedidas/MCP) — y accionable como mini-aplicación, no solo visualización: KPIs + gráfico explicativo siempre (los KPIs filtran al pulsarlos y quedan marcados como filtro activo; al repulsar, quitan el filtro), navegación interna (filtros, búsqueda, vistas, detalle por fila), selección múltiple con checkboxes + acciones masivas («aprobar seleccionados», «rechazar todos»…) vía `cwp.callTool` sobre los marcados (lote en una llamada si la tool admite arrays), acciones por fila coherentes con su estado y respaldadas solo por tools concedidas reales, y `agente_mensajear` ({destino, mensaje, canal?, asunto?}) para avisar a otros agentes por el bus (las escrituras piden confirmación del usuario); `markdown` u Office cuando sea un documento formal a revisar o retocar.
- Calidad de documento: estructura clara (título, secciones, tablas si ayudan), redacción profesional, cifras siempre con fuente y periodo — nunca placeholders ni texto de relleno.

## MCP requeridos
- `MCP-ANALITICA`
- `MCP-AFILIADOS`

## MCP opcionales (si el agente los tiene)
- `MCP-YOUTUBE`
- `MCP-META`
- `MCP-TIKTOK`
- `MCP-CONTENIDOS`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-07-responsable-analitica|DW-07-responsable-analitica]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-CONCLUSIONES|SK-CONCLUSIONES]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-METRICAS-DIARIAS|SK-METRICAS-DIARIAS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-INFORME-RENDIMIENTO|SK-INFORME-RENDIMIENTO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
