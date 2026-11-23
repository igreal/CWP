---
id: SK-ESTADO-PROYECTO
tipo: skill
nombre: Estado de proyectos desde Jira
categoria: Gobierno
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-01]
mcp_requeridos: [MCP-JIRA, MCP-SHEETS, MCP-DOCS]
---

# SK-ESTADO-PROYECTO · Estado de proyectos desde Jira

## Descripción
Compone el estado real de cada proyecto desde Jira: hitos, desviaciones y bloqueos, para la pestaña `Proyectos` y el informe pre-reunión.

## Cuándo usarla
La víspera de cada reunión de seguimiento (trigger 17:00), cuando cambia un hito o a petición.

## Entradas
- Lista de proyectos activos de la pestaña `Proyectos` (clave Jira por proyecto)
- Jira: `jira_buscar` con las JQL de referencia ([[MCP-JIRA]]), `jira_incidencia` para detalle
- Informe de incidentes de DW-03 si un bloqueo es de sistema

## Procedimiento
1. Lista proyectos y sus claves Jira desde `Proyectos`.
2. Por proyecto: `jira_buscar` (hitos del epic, bloqueados, vencidos, sin actualizar > 14 días) y `jira_incidencia` donde falte detalle.
3. Calcula: % de avance de issues, hito próximo y su desviación vs compromiso, bloqueos con causa.
4. Actualiza la pestaña `Proyectos` (estado, hito actual, desviación días, bloqueo, fecha de la foto).
5. Redacta el informe pre-reunión con `docs_desde_plantilla` (informe_estado_proyecto): por proyecto, semáforo, hitos, desviaciones, bloqueos, propuesta de agenda.
6. Emite `hito_en_riesgo` cuando un hito se desvía o un bloqueo lo amenaza.
7. Al cerrar, destila en el área `aprendizajes` (`escribir_conocimiento`) lo que sirva para próximas ejecuciones: cifras clave con su fuente, incidencias encontradas y decisiones — un documento por ejecución en `aprendizajes/<skill>-<fecha>.md`.

## Salidas
- Pestaña `Proyectos` actualizada
- Informe pre-reunión (borrador)
- `hito_en_riesgo` en su caso

## Validaciones y guardarraíles
- Jira solo lectura: nunca crear, comentar ni transicionar.
- Cada cifra con fuente (issue, JQL, fecha de consulta); sin estimaciones propias.
- Si Jira no responde: informe con la última foto del cuaderno, indicando su fecha.

## MCP requeridos
- `MCP-JIRA`, `MCP-SHEETS`, `MCP-DOCS`

## Nivel de riesgo
Bajo: informe interno en borrador.

## Notas relacionadas
- [[DW-01-pmo-proyectos]]
- [[MCP-JIRA]]
- [[SOP-01-ciclo-reunion-seguimiento]]
- [[SK-CONTROL-SISTEMAS]]
