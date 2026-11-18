---
id: SK-GENERAR-VIDEO
tipo: skill
nombre: Generar vídeo
categoria: Vídeo
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-06]
mcp_requeridos: [MCP-COMFYUI, MCP-DAM]
mcp_opcionales: []
---

# SK-GENERAR-VIDEO · Generar vídeo

## Descripción
Genera planos de vídeo o animaciones con *workflows* aprobados.

## Cuándo usarla
Cuando un agente autorizado (DW-06) necesite: genera planos de vídeo o animaciones con *workflows* aprobados.

## Entradas
- Storyboard
- Imágenes clave

## Procedimiento
1. Solicitar franja de GPU.
2. Generar planos (imagen→vídeo / texto→vídeo).
3. Seleccionar tomas.
4. Registrar ficha técnica por plano.

## Salidas
- Planos candidatos

## Validaciones y guardarraíles
- Coherencia temporal revisada por DW-16.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-COMFYUI`
- `MCP-DAM`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-06-productor-video-animacion]]
- [[SK-EDICION-IMAGEN]]
- [[SK-GENERAR-IMAGEN]]
- [[SK-MONTAJE-VIDEO]]
- [[SK-STORYBOARD]]
- [[MCP-COMFYUI]]
- [[MCP-DAM]]
