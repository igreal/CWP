---
id: SK-CONTROL-MOROSIDAD
tipo: skill
nombre: Control de morosidad
categoria: Recibos
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-06]
mcp_requeridos: [MCP-CONTAPLUS, MCP-SHEETS]
mcp_opcionales: [MCP-GMAIL, MCP-DOCS]
---

# SK-CONTROL-MOROSIDAD · Control de morosidad

## Descripción
Actualiza cada semana la pestaña Morosidad desde ContaPlus y decide la acción de cada deuda según su fase.

## Cuándo usarla
Semanalmente y antes de cada junta.

## Entradas
- Deudores de ContaPlus
- Pestaña Morosidad
- KB-MOROSIDAD

## Procedimiento
1. `contaplus_deudores` por comunidad.
2. Crear o actualizar la fila de cada deudor.
3. Determinar la fase por umbrales y fechas.
4. Preparar la acción de la fase (recordatorio, aviso, requerimiento).
5. Marcar «Saldada» cuando la deuda llegue a 0.
6. Resumen por comunidad para HUM-03.

## Salidas
- Pestaña Morosidad actualizada
- Borradores de acciones

## Validaciones y guardarraíles
- Importes siempre de ContaPlus con fecha de corte.
- Solo al propio deudor.
- Sin consentimiento electrónico → carta (HUM-03).
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTAPLUS`
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`
- `MCP-DOCS`

## Nivel de riesgo
Alto: impacto económico o legal (plazos, deudas, acuerdos); revisión humana obligatoria y doble comprobación.

## Notas relacionadas
- [[DW-06-recibos-morosidad]]
- [[SK-CERTIFICADO-DEUDA]]
- [[SK-NOTIFICAR-ACUERDOS]]
- [[SK-OBLIGACIONES-FISCALES]]
- [[SK-RECLAMACION-DEUDA]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
