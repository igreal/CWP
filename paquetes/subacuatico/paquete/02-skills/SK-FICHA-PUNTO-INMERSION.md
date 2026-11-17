---
id: SK-FICHA-PUNTO-INMERSION
tipo: skill
nombre: Ficha de punto de inmersión
categoria: Redacción
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-03]
mcp_requeridos: [MCP-RAG]
mcp_opcionales: []
---

# SK-FICHA-PUNTO-INMERSION · Ficha de punto de inmersión

## Descripción
Redacta la ficha estandarizada de un punto de inmersión.

## Cuándo usarla
Cuando un agente autorizado (DW-03) necesite: redacta la ficha estandarizada de un punto de inmersión.

## Entradas
- Dossier del punto

## Procedimiento
1. Bloque de datos: zona, profundidad mín./máx., nivel recomendado, acceso, corrientes, mejor época, temperatura y visibilidad típicas, protección.
2. Descripción de la inmersión (recorrido típico).
3. Qué ver (especies con enlace a sus fichas).
4. Consejos de seguridad y normativa.
5. Centros que lo operan.

## Salidas
- Ficha en formato del CMS

## Validaciones y guardarraíles
- Datos variables expresados como rangos y con fecha de revisión.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RAG`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-03-redactor-editorial]]
- [[SK-FICHA-ESPECIE]]
- [[paquetes/subacuatico/paquete/02-skills/SK-GUION-VIDEO|SK-GUION-VIDEO]]
- [[SK-INVESTIGAR-PUNTO-INMERSION]]
- [[SK-REDACTAR-ARTICULO]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
