---
id: SK-VIGILANCIA-ACTUALIDAD
tipo: skill
nombre: Vigilancia de actualidad
categoria: Estrategia
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-01, DW-02]
mcp_requeridos: [MCP-WEB, MCP-RAG]
mcp_opcionales: []
---

# SK-VIGILANCIA-ACTUALIDAD · Vigilancia de actualidad

## Descripción
Detecta noticias y novedades relevantes del sector del buceo y del medio marino.

## Cuándo usarla
Cuando un agente autorizado (DW-01, DW-02) necesite: detecta noticias y novedades relevantes del sector del buceo y del medio marino.

## Entradas
- Fuentes vigiladas (organismos, reservas marinas, certificadoras, ciencia, prensa sectorial)

## Procedimiento
1. Barrido diario.
2. Filtrar por relevancia para la audiencia hispana.
3. Resumir con fuente y fecha.
4. Proponer pieza o actualización.

## Salidas
- Alertas con propuesta

## Validaciones y guardarraíles
- No publicar rumores; siempre fuente primaria.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-WEB`
- `MCP-RAG`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-01-estratega-contenidos-seo]]
- [[DW-02-investigador-documentalista]]
- [[SK-BRIEFING]]
- [[SK-INVESTIGACION-SEO]]
- [[SK-REVISION-AMBIENTAL]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
- [[MCP-WEB]]
