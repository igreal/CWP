---
id: SK-PRIORIZAR-TAREAS
tipo: skill
nombre: Priorizar y asignar tareas
categoria: Coordinación
version: 1.0.0
estado: demo
riesgo: bajo
usada_por:
- DW-00
mcp_requeridos:
- MCP-CWP-CORE
mcp_opcionales: []
---

# SK-PRIORIZAR-TAREAS · Priorizar y asignar tareas

## Descripción
Ordena el trabajo por plazo regulatorio, riesgo para el paciente e impacto en suministro.

## Cuándo usarla
Cuando un agente autorizado (DW-00) lo necesite.

## Procedimiento
1. Leer cola de eventos.
2. Calcular plazo y criticidad.
3. Asignar al Digital Worker del puesto.
4. Registrar la asignación.

## Validaciones y guardarraíles
- Nada se inventa: todo dato procede de una fuente trazable.
- Respetar siempre KB-ORG-04 y KB-SEGURIDAD-ETICA.

## Nivel de riesgo
Bajo

## Notas relacionadas
- [[DW-00-coordinador-de-operaciones-digitales]]
- [[SK-AUDITAR-ALCOA]]
- [[SK-PARTE-OPERATIVO]]
- [[SK-RESUMEN-EJECUTIVO]]
- [[paquetes/farma-genericos/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[SK-PRIORIZAR-TRABAJO]]
