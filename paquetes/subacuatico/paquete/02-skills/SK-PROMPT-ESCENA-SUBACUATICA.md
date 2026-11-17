---
id: SK-PROMPT-ESCENA-SUBACUATICA
tipo: skill
nombre: Dirección de arte y prompt de escena subacuática
categoria: Visual sintético
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-RAG, MCP-COMFYUI]
mcp_opcionales: []
---

# SK-PROMPT-ESCENA-SUBACUATICA · Dirección de arte y prompt de escena subacuática

## Descripción
Convierte una necesidad visual en dirección de arte y prompts para escenas submarinas creíbles.

## Cuándo usarla
Cuando un agente autorizado (DW-05) necesite: convierte una necesidad visual en dirección de arte y prompts para escenas submarinas creíbles.

## Entradas
- Necesidad visual
- Estilo aprobado
- Lugar real (opcional)
- Especies

## Procedimiento
1. Definir profundidad y luz (luz natural con pérdida de rojos, o iluminación artificial con focos/flash).
2. Definir agua: turbidez, partículas, color (mediterráneo azul, atlántico verdoso, tropical turquesa).
3. Definir lente y distancia (gran angular, macro).
4. Componer: sujeto, buzo si procede, fondo.
5. Si hay lugar real: restringir a elementos documentados.
6. Redactar prompt positivo/negativo y seleccionar *workflow*, modelo y ControlNet.

## Salidas
- Ficha de dirección de arte + prompts

## Validaciones y guardarraíles
- Ninguna persona real, artista concreto o marca no autorizada en el prompt.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RAG`
- `MCP-COMFYUI`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-05-director-arte-sintetico]]
- [[SK-ESQUEMA-PUNTO-INMERSION]]
- [[SK-GENERAR-IMAGEN]]
- [[SK-PRODUCTO-EN-ESCENA]]
- [[MCP-COMFYUI]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
- [[04-guia-visual-sintetica]]
