---
id: SK-FICHA-ESPECIE
tipo: skill
nombre: Ficha de especie
categoria: Redacción
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-03]
mcp_requeridos: [MCP-RAG]
mcp_opcionales: []
---

# SK-FICHA-ESPECIE · Ficha de especie

## Descripción
Redacta la ficha estandarizada de una especie.

## Cuándo usarla
Cuando un agente autorizado (DW-03) necesite: redacta la ficha estandarizada de una especie.

## Entradas
- Dossier de especie

## Procedimiento
1. Nombre científico (cursiva) y comunes.
2. Cómo reconocerla.
3. Dónde y a qué profundidad verla.
4. Comportamiento y curiosidades verificadas.
5. Estado de conservación.
6. Cómo observarla sin molestar.

## Salidas
- Ficha en formato del CMS

## Validaciones y guardarraíles
- Ilustración asociada con rasgos diagnósticos correctos.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RAG`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-03-redactor-editorial]]
- [[SK-FICHA-PUNTO-INMERSION]]
- [[paquetes/subacuatico/paquete/02-skills/SK-GUION-VIDEO|SK-GUION-VIDEO]]
- [[SK-ILUSTRACION-CIENTIFICA-TECNICA]]
- [[SK-INVESTIGAR-ESPECIE]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
