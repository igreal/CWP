---
id: SK-PRIORIZAR-PLANIFICAR
tipo: skill
nombre: Priorizar y planificar producción
categoria: Operaciones
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-00]
mcp_requeridos: [MCP-CWP-CORE]
mcp_opcionales: [MCP-COMFYUI]
---

# SK-PRIORIZAR-PLANIFICAR · Priorizar y planificar producción

## Descripción
Convierte un brief en una pieza planificada con etapas, agentes, fechas y reserva de GPU, y mantiene la cola priorizada.

## Cuándo usarla
Cuando un agente autorizado (DW-00) necesite: convierte un brief en una pieza planificada con etapas, agentes, fechas y reserva de GPU, y mantiene la cola priorizada.

## Entradas
- Brief aprobado
- Catálogo de tipos de pieza
- Estado de colas y agenda de GPU

## Procedimiento
1. Determinar el tipo de pieza y su cadena de etapas obligatorias (KB-TIPOS-PIEZA).
2. Estimar esfuerzo por etapa y necesidades de GPU (imágenes, segundos de vídeo, minutos de audio).
3. Asignar agentes y fechas internas hacia atrás desde la fecha de publicación/entrega.
4. Reservar franja de GPU (diurna ligera / nocturna pesada).
5. Publicar asignaciones con mensaje de traspaso estándar y vigilar confirmaciones.

## Salidas
- Plan de la pieza + asignaciones + reservas

## Validaciones y guardarraíles
- Ninguna etapa obligatoria puede omitirse.
- No comprometer fechas externas.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CWP-CORE`

## MCP opcionales (si el agente los tiene)
- `MCP-COMFYUI`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[SK-PRIORIZAR-TAREAS]]
- [[DW-00-coordinador-produccion]]
- [[SK-BRIEFING]]
- [[SK-GENERAR-VIDEO]]
- [[SK-QA-VISUAL-IA]]
- [[MCP-COMFYUI]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
