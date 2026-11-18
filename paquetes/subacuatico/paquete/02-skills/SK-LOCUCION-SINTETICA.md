---
id: SK-LOCUCION-SINTETICA
tipo: skill
nombre: Locución sintética
categoria: Audio
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-07]
mcp_requeridos: [MCP-VOZ, MCP-DAM]
mcp_opcionales: []
---

# SK-LOCUCION-SINTETICA · Locución sintética

## Descripción
Produce locuciones con voces del catálogo aprobado.

## Cuándo usarla
Cuando un agente autorizado (DW-07) necesite: produce locuciones con voces del catálogo aprobado.

## Entradas
- Guion
- Voz del catálogo
- Idioma

## Procedimiento
1. Preparar texto con marcas de pausa y pronunciación.
2. Sintetizar.
3. Revisar pronunciaciones.
4. Normalizar.

## Salidas
- Pista de locución

## Validaciones y guardarraíles
- Voz con licencia/consentimiento vigente para ese uso.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-VOZ`
- `MCP-DAM`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-07-voz-audio]]
- [[SK-MONTAJE-VIDEO]]
- [[SK-MUSICA-Y-SONIDO]]
- [[SK-ONBOARDING-CLIENTE]]
- [[SK-PROGRAMAR-REDES]]
- [[MCP-DAM]]
- [[MCP-VOZ]]
