---
id: SK-PARTE-DIARIO-CIO
tipo: skill
nombre: Parte diario del CIO
categoria: Coordinación
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-00]
mcp_requeridos: [MCP-SHEETS, MCP-M365, MCP-DOCS]
---

# SK-PARTE-DIARIO-CIO · Parte diario del CIO

## Descripción
Resume para el CIO el día que empieza: agenda, compromisos, estado de proyectos, presupuesto y sistemas, con lo que necesita su decisión.

## Cuándo usarla
Cada mañana laborable (trigger 07:45) o a petición de HUM-01.

## Entradas
- Cuaderno de control: pestañas `Reuniones`, `Compromisos`, `Proyectos`, `Presupuesto`, `Incidentes`, `Alertas_Azure`, `Disponibilidad` (`sheets_consultar`)
- Resúmenes que DW-01/02/03 dejan en el cuaderno o reportan por el bus
- Correo de la oficina (`m365_correo_buscar`) si hay convocatorias o avisos del día

## Procedimiento
1. Agenda del día desde `Reuniones`: reuniones, hora, asistentes, si ya tienen agenda/dosier.
2. Compromisos: pendientes de `Compromisos`, marcando vencidos y los que vencen esta semana.
3. Estado: incidencias de proyectos (de DW-01/pestaña Proyectos), desviaciones (DW-02/Presupuesto), sistemas (DW-03/Incidentes+Alertas_Azure+Disponibilidad).
4. Redacta: agenda · compromisos · proyectos · presupuesto · sistemas · **decisiones que pide el CIO**.
5. Entrega: fila en `Reuniones`/pestaña del día o documento/borrador para HUM-01.
6. Al cerrar, destila en el área `aprendizajes` (`escribir_conocimiento`) lo que sirva para próximas ejecuciones: cifras clave con su fuente, incidencias encontradas y decisiones — un documento por ejecución en `aprendizajes/<skill>-<fecha>.md`.

## Salidas
- Parte diario para HUM-01 (cuaderno o documento)
- `compromiso_vencido` si hay compromisos vencidos sin resolver

## Validaciones y guardarraíles
- Cifras solo del cuaderno o de los DW; cada bloque indica su fuente.
- Si una fuente falla, el parte lo dice («sin datos Azure desde …»).
- Nada sale a otros destinatarios: el parte es solo para HUM-01.

## MCP requeridos
- `MCP-SHEETS`, `MCP-M365`, `MCP-DOCS`

## Nivel de riesgo
Bajo: resumen interno para el CIO.

## Notas relacionadas
- [[DW-00-chief-of-staff]]
- [[SK-ESTADO-PROYECTO]]
- [[SK-DESVIACIONES-PRESUPUESTO]]
- [[SK-CONTROL-SISTEMAS]]
- [[MCP-SHEETS]]
