---
id: SK-SUBTITULADO
tipo: skill
nombre: Subtitulado
categoria: Vídeo
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-06, DW-07, DW-08]
mcp_requeridos: []
mcp_opcionales: [MCP-RENDER]
---

# SK-SUBTITULADO · Subtitulado

## Descripción
Genera y sincroniza subtítulos en varios idiomas.

## Cuándo usarla
Cuando un agente autorizado (DW-06, DW-07, DW-08) necesite: genera y sincroniza subtítulos en varios idiomas.

## Entradas
- Vídeo
- Guion/locución
- Traducciones

## Procedimiento
1. Transcribir o partir del guion.
2. Sincronizar.
3. Normas de legibilidad (caracteres por línea y segundo).
4. Exportar SRT/VTT e incrustados si procede.

## Salidas
- Subtítulos

## Validaciones y guardarraíles
- Nombres científicos correctos.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos

## MCP opcionales (si el agente los tiene)
- `MCP-RENDER`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-06-productor-video-animacion]]
- [[DW-07-voz-audio]]
- [[DW-08-localizacion]]
- [[SK-GENERAR-VIDEO]]
- [[SK-MONTAJE-VIDEO]]
- [[SK-STORYBOARD]]
- [[SK-TRADUCIR-ADAPTAR]]
- [[MCP-RENDER]]
