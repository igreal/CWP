---
id: SK-PRODUCTO-EN-ESCENA
tipo: skill
nombre: Producto en escena
categoria: Visual sintético
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-05]
mcp_requeridos: [MCP-COMFYUI, MCP-DAM]
mcp_opcionales: []
---

# SK-PRODUCTO-EN-ESCENA · Producto en escena

## Descripción
Integra productos reales de marcas cliente en escenas submarinas sintéticas con fidelidad total al producto.

## Cuándo usarla
Cuando un agente autorizado (DW-05) necesite: integra productos reales de marcas cliente en escenas submarinas sintéticas con fidelidad total al producto.

## Entradas
- Assets oficiales del producto
- Autorización de la marca
- Escena

## Procedimiento
1. Construir referencia del producto (fotos oficiales, 3D).
2. Generar escena y componer producto sin alterarlo.
3. Comprobar uso correcto del producto (montaje, posición, funcionamiento).
4. Revisión de la marca.

## Salidas
- Imágenes de producto

## Validaciones y guardarraíles
- Prohibido atribuir al producto prestaciones o usos no reales.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-COMFYUI`
- `MCP-DAM`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-05-director-arte-sintetico]]
- [[SK-AVATAR-CONSISTENTE]]
- [[SK-CONSENTIMIENTO-IMAGEN-VOZ]]
- [[SK-ILUSTRACION-CIENTIFICA-TECNICA]]
- [[SK-REVISION-DERECHOS]]
- [[MCP-COMFYUI]]
- [[MCP-DAM]]
