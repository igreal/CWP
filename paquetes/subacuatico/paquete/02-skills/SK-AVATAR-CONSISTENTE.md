---
id: SK-AVATAR-CONSISTENTE
tipo: skill
nombre: Avatar o personaje consistente
categoria: Visual sintético
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-05]
mcp_requeridos: [MCP-COMFYUI, MCP-DAM]
mcp_opcionales: []
---

# SK-AVATAR-CONSISTENTE · Avatar o personaje consistente

## Descripción
Crea y mantiene personajes consistentes (mascotas de marca, buzos modelo) entre piezas.

## Cuándo usarla
Cuando un agente autorizado (DW-05) necesite: crea y mantiene personajes consistentes (mascotas de marca, buzos modelo) entre piezas.

## Entradas
- Definición del personaje
- Consentimiento si se basa en persona real

## Procedimiento
1. Hoja de personaje.
2. Entrenar o configurar consistencia (LoRA/referencias) con material autorizado.
3. Pruebas de consistencia.
4. Registro de uso permitido.

## Salidas
- Personaje aprobado + hoja

## Validaciones y guardarraíles
- Basado en persona real ⇒ consentimiento específico vigente; nunca menores ni personas públicas.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-COMFYUI`
- `MCP-DAM`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-05-director-arte-sintetico]]
- [[SK-CONSENTIMIENTO-IMAGEN-VOZ]]
- [[SK-ILUSTRACION-CIENTIFICA-TECNICA]]
- [[SK-PRODUCTO-EN-ESCENA]]
- [[SK-REVISION-DERECHOS]]
- [[MCP-COMFYUI]]
- [[MCP-DAM]]
