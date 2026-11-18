---
id: SK-MONTAJE-VIDEO
tipo: skill
nombre: Montaje de vídeo
categoria: Vídeo
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-06]
mcp_requeridos: [MCP-RENDER, MCP-DAM]
mcp_opcionales: []
---

# SK-MONTAJE-VIDEO · Montaje de vídeo

## Descripción
Monta la pieza final combinando planos, audio, rótulos y formatos.

## Cuándo usarla
Cuando un agente autorizado (DW-06) necesite: monta la pieza final combinando planos, audio, rótulos y formatos.

## Entradas
- Planos
- Locución y música
- Rótulos

## Procedimiento
1. Montaje por storyboard.
2. Rótulos y avisos de contenido sintético.
3. Mezcla de audio.
4. Exportar formatos 16:9, 9:16, 1:1.
5. Créditos de autores reales y modelos.

## Salidas
- Vídeo final en formatos

## Validaciones y guardarraíles
- Solo activos con licencia en el DAM.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RENDER`
- `MCP-DAM`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-06-productor-video-animacion]]
- [[SK-GENERAR-VIDEO]]
- [[paquetes/subacuatico/paquete/02-skills/SK-GUION-VIDEO|SK-GUION-VIDEO]]
- [[SK-LOCUCION-SINTETICA]]
- [[SK-STORYBOARD]]
- [[MCP-DAM]]
- [[MCP-RENDER]]
