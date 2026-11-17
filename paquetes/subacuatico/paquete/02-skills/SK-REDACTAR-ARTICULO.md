---
id: SK-REDACTAR-ARTICULO
tipo: skill
nombre: Redactar artículo
categoria: Redacción
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-03]
mcp_requeridos: [MCP-RAG]
mcp_opcionales: [MCP-CMS]
---

# SK-REDACTAR-ARTICULO · Redactar artículo

## Descripción
Escribe artículos, guías, reportajes y noticias con la voz de Subacuático.com.

## Cuándo usarla
Cuando un agente autorizado (DW-03) necesite: escribe artículos, guías, reportajes y noticias con la voz de Subacuático.com.

## Entradas
- Brief
- Dossier

## Procedimiento
1. Titular y entradilla que prometan lo que el texto cumple.
2. Estructura escaneable (H2/H3, listas cuando aportan).
3. Hechos solo del dossier, marcados con su fuente.
4. Seguridad y respeto al medio integrados.
5. Enlazado interno a fichas de puntos, especies y centros.
6. Necesidades visuales detalladas.

## Salidas
- Borrador + metadatos + mapa de afirmaciones

## Validaciones y guardarraíles
- Sin consejo médico individual.
- Sin plagio ni paráfrasis cercana.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RAG`

## MCP opcionales (si el agente los tiene)
- `MCP-CMS`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-03-redactor-editorial]]
- [[SK-FICHA-ESPECIE]]
- [[SK-FICHA-PUNTO-INMERSION]]
- [[SK-GESTION-COMUNIDAD]]
- [[paquetes/subacuatico/paquete/02-skills/SK-GUION-VIDEO|SK-GUION-VIDEO]]
- [[MCP-CMS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
