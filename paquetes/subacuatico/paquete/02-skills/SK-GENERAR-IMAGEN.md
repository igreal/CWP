---
id: SK-GENERAR-IMAGEN
tipo: skill
nombre: Generar imagen
categoria: Visual sintético
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-COMFYUI, MCP-DAM]
mcp_opcionales: []
---

# SK-GENERAR-IMAGEN · Generar imagen

## Descripción
Ejecuta *workflows* aprobados de ComfyUI para producir imágenes candidatas y registra su ficha técnica.

## Cuándo usarla
Cuando un agente autorizado (DW-05) necesite: ejecuta *workflows* aprobados de ComfyUI para producir imágenes candidatas y registra su ficha técnica.

## Entradas
- Ficha de dirección de arte
- Workflow aprobado

## Procedimiento
1. Buscar antes en el DAM activos reutilizables.
2. Enviar a cola con semillas y parámetros.
3. Generar variantes; preseleccionar.
4. Registrar modelo, versión, workflow, semilla, prompt, referencias.
5. Guardar como candidatos en el DAM.

## Salidas
- Imágenes candidatas + ficha técnica (`visual.generado`)

## Validaciones y guardarraíles
- Solo modelos y LoRAs de la lista aprobada.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-COMFYUI`
- `MCP-DAM`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-05-director-arte-sintetico]]
- [[SK-EDICION-IMAGEN]]
- [[SK-GENERAR-VIDEO]]
- [[SK-PRODUCTO-EN-ESCENA]]
- [[SK-PROMPT-ESCENA-SUBACUATICA]]
- [[MCP-COMFYUI]]
- [[MCP-DAM]]
