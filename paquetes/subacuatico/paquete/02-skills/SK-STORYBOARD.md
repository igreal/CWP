---
id: SK-STORYBOARD
tipo: skill
nombre: Storyboard
categoria: Vídeo
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-06]
mcp_requeridos: [MCP-DAM]
mcp_opcionales: [MCP-COMFYUI]
---

# SK-STORYBOARD · Storyboard

## Descripción
Convierte un guion en lista de planos con origen, duración y referencia visual.

## Cuándo usarla
Cuando un agente autorizado (DW-06) necesite: convierte un guion en lista de planos con origen, duración y referencia visual.

## Entradas
- Guion

## Procedimiento
1. Desglosar en planos.
2. Asignar origen (real del DAM / sintético / animación / gráfico).
3. Duraciones y transiciones.
4. Miniaturas de referencia.

## Salidas
- Storyboard

## Validaciones y guardarraíles
- Planos que representan un lugar real: priorizar metraje real.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DAM`

## MCP opcionales (si el agente los tiene)
- `MCP-COMFYUI`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-06-productor-video-animacion]]
- [[SK-GENERAR-VIDEO]]
- [[SK-MONTAJE-VIDEO]]
- [[SK-QA-VISUAL-IA]]
- [[SK-SUBTITULADO]]
- [[MCP-COMFYUI]]
- [[MCP-DAM]]
