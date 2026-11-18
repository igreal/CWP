---
id: SK-NEWSLETTER
tipo: skill
nombre: Newsletter
categoria: Redacción
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-03, DW-10]
mcp_requeridos: [MCP-RAG]
mcp_opcionales: [MCP-NEWSLETTER]
---

# SK-NEWSLETTER · Newsletter

## Descripción
Compone la newsletter semanal.

## Cuándo usarla
Cuando un agente autorizado (DW-03, DW-10) necesite: compone la newsletter semanal.

## Entradas
- Piezas de la semana
- Actualidad
- Patrocinio si lo hay

## Procedimiento
1. Selección y orden.
2. Textos breves con enlaces.
3. Bloque patrocinado identificado.
4. Asunto y preheader con test A/B.

## Salidas
- Newsletter lista para aprobación

## Validaciones y guardarraíles
- Baja sencilla y base legal de envío.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RAG`

## MCP opcionales (si el agente los tiene)
- `MCP-NEWSLETTER`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-03-redactor-editorial]]
- [[DW-10-publicacion-comunidad]]
- [[SK-BRIEFING]]
- [[SK-COPY-REDES]]
- [[SK-MEDIA-KIT]]
- [[paquetes/subacuatico/paquete/02-skills/SK-PROPUESTA-COMERCIAL|SK-PROPUESTA-COMERCIAL]]
- [[MCP-NEWSLETTER]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
