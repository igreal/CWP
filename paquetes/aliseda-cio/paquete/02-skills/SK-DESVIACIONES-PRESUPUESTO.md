---
id: SK-DESVIACIONES-PRESUPUESTO
tipo: skill
nombre: Desviaciones de presupuesto IT
categoria: Gobierno
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-02]
mcp_requeridos: [MCP-SHEETS, MCP-UTILS]
mcp_opcionales: [MCP-AZURE, MCP-DOCS]
---

# SK-DESVIACIONES-PRESUPUESTO · Desviaciones de presupuesto IT

## Descripción
Contrasta gasto real vs presupuesto IT por capítulo y partida — incluidos costes Azure, licencias y ejecución de Infor ION — y emite el informe de desviaciones con semáforo.

## Cuándo usarla
Semanal (trigger lunes 09:00), mensual con el cierre ([[SOP-02-control-presupuestario-mensual]]) o cuando una fuente muestra una desviación.

## Entradas
- Pestaña `Presupuesto` (capítulo, partida, anual, comprometido, real)
- Pestaña `Costes_Azure` y `azure_costes`/`azure_presupuestos` si MCP-AZURE está activo
- Pestaña `Ejecucion_ION` o Excel exportado de ION (con fecha de exportación)
- Pestaña `Licencias` (contratadas, consumidas, renovación)
- Umbrales de [[KB-PRESUPUESTO]] (verde/ámbar/rojo)

## Procedimiento
1. Lee `Presupuesto` y calcula ejecución vs previsto por capítulo (pro-rata del año).
2. Azure: consulta `azure_costes`/`azure_presupuestos` si el conector está activo; si no, la pestaña `Costes_Azure` citando su fecha.
3. ION: lee `Ejecucion_ION` o el Excel (`excel_rango`): hitos facturados, certificaciones, desviación; cita la fecha de exportación.
4. Licencias: consumidas vs contratadas y renovaciones a 60 días.
5. Aplica umbrales verde/ámbar/rojo de KB-PRESUPUESTO y redacta el informe (informe_desviaciones).
6. Rojo → `desviacion_roja` inmediata a HUM-01; ámbar → entra en el informe.
7. Al cerrar, destila en el área `aprendizajes` (`escribir_conocimiento`) lo que sirva para próximas ejecuciones: cifras clave con su fuente, incidencias encontradas y decisiones — un documento por ejecución en `aprendizajes/<skill>-<fecha>.md`.

## Salidas
- Informe de desviaciones (borrador, `docs_desde_plantilla` si MCP-DOCS activo; si no, fila/pestaña)
- Pestañas `Presupuesto`/`Costes_Azure`/`Licencias` actualizadas con la foto
- `desviacion_roja` en su caso

## Validaciones y guardarraíles
- Ninguna cifra sin fuente y fecha; ION siempre con fecha de exportación.
- Las acciones correctivas se proponen, no se ejecutan: las decide HUM-01.
- Anomalías Azure con sospecha operativa se derivan a DW-03.

## MCP requeridos
- `MCP-SHEETS`, `MCP-UTILS`

## MCP opcionales
- `MCP-AZURE` (cuando exista), `MCP-DOCS` (informe como documento)

## Nivel de riesgo
Medio: el informe alimenta decisiones económicas; un error de cifra o de umbral tiene impacto.

## Notas relacionadas
- [[DW-02-finops-presupuesto]]
- [[KB-PRESUPUESTO]]
- [[MCP-AZURE]]
- [[SOP-02-control-presupuestario-mensual]]
