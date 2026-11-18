---
id: SK-QA-VISUAL-IA
tipo: skill
nombre: QA visual de contenido sintético
categoria: Calidad
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-16]
mcp_requeridos: [MCP-DAM]
mcp_opcionales: [MCP-COMFYUI]
---

# SK-QA-VISUAL-IA · QA visual de contenido sintético

## Descripción
Inspecciona imágenes y vídeos buscando artefactos de IA y errores físicos submarinos.

## Cuándo usarla
Cuando un agente autorizado (DW-16) necesite: inspecciona imágenes y vídeos buscando artefactos de IA y errores físicos submarinos.

## Entradas
- Candidato visual

## Procedimiento
1. Pasar la lista de KB-GUIA-VISUAL §5.
2. Comprobar calidad técnica y formatos.
3. Clasificar defectos (bloqueante/mayor/menor) con localización.

## Salidas
- Informe de QA (`qa.superado` o devolución)

## Validaciones y guardarraíles
- Un bloqueante impide avanzar.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DAM`

## MCP opcionales (si el agente los tiene)
- `MCP-COMFYUI`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-16-control-calidad-visual]]
- [[SK-EDICION-IMAGEN]]
- [[SK-LICENCIAR-STOCK]]
- [[SK-QA-MARCA]]
- [[SK-STORYBOARD]]
- [[MCP-COMFYUI]]
- [[MCP-DAM]]
