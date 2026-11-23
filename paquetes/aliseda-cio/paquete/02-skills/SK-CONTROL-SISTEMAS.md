---
id: SK-CONTROL-SISTEMAS
tipo: skill
nombre: Control diario de sistemas
categoria: Operaciones
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-03]
mcp_requeridos: [MCP-JIRA, MCP-SHEETS]
mcp_opcionales: [MCP-AZURE, MCP-UTILS]
---

# SK-CONTROL-SISTEMAS · Control diario de sistemas

## Descripción
Revisión diaria de los sistemas críticos: incidentes abiertos en Jira, alertas de Azure Monitor, disponibilidad vs SLA y tendencia de tickets.

## Cuándo usarla
Cada mañana laborable (trigger 07:30, [[SOP-03-revision-diaria-sistemas]]) o ante un aviso de incidente.

## Entradas
- Jira: `jira_buscar` con las JQL de incidentes (abiertos, críticos, SLA vencido) y tickets de la semana
- Azure: `azure_alertas`, `azure_salud_recursos`, `azure_metricas` si MCP-AZURE está activo; si no, pestañas `Alertas_Azure`/`Disponibilidad`
- Sistemas críticos y SLAs de [[KB-ORG-06]]
- Pestañas `Incidentes`, `Alertas_Azure`, `Disponibilidad` del cuaderno

## Procedimiento
1. Incidentes abiertos: `jira_buscar` por criticidad y antigüedad; los que superan SLA, marcados.
2. Alertas Azure activas y salud de recursos críticos (o última foto del cuaderno si no hay conector).
3. Disponibilidad del mes por sistema vs su SLA objetivo.
4. Tendencia de tickets de la semana: volumen, tipos, focos recurrentes.
5. Actualiza `Incidentes`, `Alertas_Azure`, `Disponibilidad` y redacta la revisión (informe_control_sistemas).
6. Incidente crítico o sistema fuera de SLA → `incidente_critico` inmediato a HUM-01 y DW-01 (impacto en proyectos).
7. Al cerrar, destila en el área `aprendizajes` (`escribir_conocimiento`) lo que sirva para próximas ejecuciones: cifras clave con su fuente, incidencias encontradas y decisiones — un documento por ejecución en `aprendizajes/<skill>-<fecha>.md`.

## Salidas
- Revisión diaria de sistemas (pestañas actualizadas + resumen para el parte)
- `incidente_critico` en su caso
- Informe de tendencia mensual

## Validaciones y guardarraíles
- Ninguna actuación sobre sistemas ni tickets: solo vigilar y reportar.
- Jira/Azure solo lectura; cada cifra con fuente y hora.
- Detalles sensibles de seguridad solo a HUM-01.

## MCP requeridos
- `MCP-JIRA`, `MCP-SHEETS`

## MCP opcionales
- `MCP-AZURE` (cuando exista), `MCP-UTILS` (exportaciones)

## Nivel de riesgo
Bajo: vigilancia interna; el aviso urgente es su valor.

## Notas relacionadas
- [[DW-03-ops-control-sistemas]]
- [[SOP-03-revision-diaria-sistemas]]
- [[MCP-AZURE]]
- [[MCP-JIRA]]
- [[SK-ESTADO-PROYECTO]]
