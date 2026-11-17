---
id: SK-PLAN-EDITORIAL
tipo: skill
nombre: Plan editorial
categoria: Estrategia
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-01]
mcp_requeridos: [MCP-ANALITICA, MCP-SEO, MCP-CMS]
mcp_opcionales: []
---

# SK-PLAN-EDITORIAL · Plan editorial

## Descripción
Construye el plan editorial mensual del medio o de un cliente combinando datos de audiencia, SEO, estacionalidad del buceo y actualidad.

## Cuándo usarla
Cuando un agente autorizado (DW-01) necesite: construye el plan editorial mensual del medio o de un cliente combinando datos de audiencia, SEO, estacionalidad del buceo y actualidad.

## Entradas
- Rendimiento del periodo anterior
- Oportunidades SEO
- Calendario de temporadas y eventos
- Objetivos

## Procedimiento
1. Revisar KPIs y piezas top/bottom.
2. Mapear temporadas (agua templada, migraciones, puentes, vacaciones) por región.
3. Equilibrar series: puntos, especies, iniciación, técnica, equipo, destinos, conservación, actualidad.
4. Asignar formatos (artículo, ficha, vídeo, reel, carrusel, newsletter).
5. Indicar necesidades visuales real/sintético por pieza.

## Salidas
- Plan mensual con piezas, formatos, fechas y objetivos

## Validaciones y guardarraíles
- Excluir temas que normalicen conductas prohibidas en KB-SEGURIDAD-ETICA.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-ANALITICA`
- `MCP-SEO`
- `MCP-CMS`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-01-estratega-contenidos-seo]]
- [[SK-BRIEFING]]
- [[paquetes/subacuatico/paquete/02-skills/SK-INFORME-RENDIMIENTO|SK-INFORME-RENDIMIENTO]]
- [[SK-INVESTIGACION-SEO]]
- [[SK-VIGILANCIA-ACTUALIDAD]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-CMS]]
- [[MCP-SEO]]
