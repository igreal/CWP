---
id: SK-EDICION-IMAGEN
tipo: skill
nombre: Edición de imagen
categoria: Visual sintético
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-COMFYUI, MCP-DAM]
mcp_opcionales: []
---

# SK-EDICION-IMAGEN · Edición de imagen

## Descripción
Corrige y mejora imágenes: inpainting, outpainting, color, upscaling, limpieza de artefactos.

## Cuándo usarla
Cuando un agente autorizado (DW-05) necesite: corrige y mejora imágenes: inpainting, outpainting, color, upscaling, limpieza de artefactos.

## Entradas
- Imagen
- Defectos de QA o petición

## Procedimiento
1. Aplicar corrección local.
2. Ajustar color según profundidad declarada.
3. Escalar al formato final.
4. Actualizar ficha técnica.

## Salidas
- Imagen corregida

## Validaciones y guardarraíles
- En fotografía real: declarar edición si va más allá de ajustes básicos.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-COMFYUI`
- `MCP-DAM`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-05-director-arte-sintetico]]
- [[SK-ESQUEMA-PUNTO-INMERSION]]
- [[SK-GENERAR-IMAGEN]]
- [[SK-GENERAR-VIDEO]]
- [[SK-QA-VISUAL-IA]]
- [[MCP-COMFYUI]]
- [[MCP-DAM]]
