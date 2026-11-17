---
id: SK-MUSICA-Y-SONIDO
tipo: skill
nombre: Música y diseño sonoro
categoria: Audio
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-07]
mcp_requeridos: [MCP-DAM, MCP-RENDER]
mcp_opcionales: [MCP-VOZ]
---

# SK-MUSICA-Y-SONIDO · Música y diseño sonoro

## Descripción
Selecciona o genera música y efectos y mezcla la banda sonora.

## Cuándo usarla
Cuando un agente autorizado (DW-07) necesite: selecciona o genera música y efectos y mezcla la banda sonora.

## Entradas
- Pieza
- Tono

## Procedimiento
1. Buscar en biblioteca con licencia o generar con modelo aprobado.
2. Diseño sonoro submarino.
3. Mezcla y sonoridad por plataforma.

## Salidas
- Banda sonora

## Validaciones y guardarraíles
- Registrar licencia de cada pista.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DAM`
- `MCP-RENDER`

## MCP opcionales (si el agente los tiene)
- `MCP-VOZ`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-07-voz-audio]]
- [[SK-CATALOGAR-ACTIVO]]
- [[SK-LOCUCION-SINTETICA]]
- [[SK-QA-MARCA]]
- [[SK-SUBTITULADO]]
- [[MCP-DAM]]
- [[MCP-RENDER]]
- [[MCP-VOZ]]
