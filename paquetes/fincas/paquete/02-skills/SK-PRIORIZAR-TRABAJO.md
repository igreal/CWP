---
id: SK-PRIORIZAR-TRABAJO
tipo: skill
nombre: Priorizar y asignar trabajo
categoria: Coordinación
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-00]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: []
---

# SK-PRIORIZAR-TRABAJO · Priorizar y asignar trabajo

## Descripción
Ordena el trabajo pendiente según la política de prioridades y lo asigna a agentes o personas.

## Cuándo usarla
Tras el parte diario o cuando entra una urgencia.

## Entradas
- Expedientes abiertos
- KB-ORG-05 §6

## Procedimiento
1. Identificar expedientes urgentes (E3) y con plazo legal.
2. Ordenar por prioridad, plazo y antigüedad.
3. Asignar responsable (columna Responsable) cuando falte.
4. Escalar los bloqueados > 5 días hábiles al supervisor.

## Salidas
- Lista priorizada y asignaciones

## Validaciones y guardarraíles
- No reasignar trabajo de una persona sin avisar a su supervisor.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto en terceros.

## Notas relacionadas
- [[SK-PRIORIZAR-TAREAS]]
- [[paquetes/fincas/paquete/01-agentes/DW-00-coordinador-operaciones|DW-00-coordinador-operaciones]]
- [[SK-HOMOLOGAR-PROVEEDOR]]
- [[paquetes/fincas/paquete/02-skills/SK-PARTE-DIARIO|SK-PARTE-DIARIO]]
- [[SK-REGISTRAR-INCIDENCIA]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
