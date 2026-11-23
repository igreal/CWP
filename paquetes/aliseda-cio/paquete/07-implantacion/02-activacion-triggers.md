---
id: IMPLANTACION-02
tipo: conocimiento-global
nombre: Activación de tareas programadas
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Activación de triggers

Los triggers se cargan desactivados (`activar_triggers: false` en config.yaml). Se activan uno a uno cuando su criterio se cumple — nunca todos de golpe.

| Trigger | Horario | Criterio de activación |
|---|---|---|
| `TRG-DW03-CONTROL-SISTEMAS` | 07:30 L-V | Las pestañas de sistemas tienen datos (Jira activo o exportación depositada) y la revisión manual de una semana coincide con la del agente ≥ 80 % |
| `TRG-DW00-PARTE-DIARIO` | 07:45 L-V | El CIO usa el parte ≥ 4 de 5 días; requiere que el trigger de DW-03 ya esté activo (alimenta sistemas) |
| `TRG-DW01-PRE-REUNION` | 17:00 L-V | MCP-JIRA activo y la pestaña Proyectos fiel a Jira en muestreo ≥ 98 % |
| `TRG-DW02-PRESUPUESTO-SEMANAL` | Lunes 09:00 | Pestaña Presupuesto completa con umbrales confirmados por el CIO |

## Cómo activar

1. `config.yaml → activar_triggers: true` y recargar el paquete, o marcar la tarea como activa en la ficha del agente (Organización → Tareas programadas).
2. Comprobar el primer barrido en el parte siguiente: contenido correcto, sin alucinaciones, fuentes citadas.
3. Si una ejecución se desvía, desactivar el trigger y corregir la skill o el conocimiento (no el motor).

## Notas relacionadas
- [[IMPLANTACION-01]]
- [[SK-PARTE-DIARIO-CIO]]
- [[SK-CONTROL-SISTEMAS]]
- [[paquetes/aliseda-cio/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
