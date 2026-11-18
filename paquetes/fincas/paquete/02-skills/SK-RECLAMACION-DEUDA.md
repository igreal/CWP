---
id: SK-RECLAMACION-DEUDA
tipo: skill
nombre: Requerimiento previo y reclamación de deuda
categoria: Recibos
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-06]
mcp_requeridos: [MCP-DOCS, MCP-CONTAPLUS]
mcp_opcionales: [MCP-SHEETS, MCP-GMAIL]
---

# SK-RECLAMACION-DEUDA · Requerimiento previo y reclamación de deuda

## Descripción
Prepara el requerimiento fehaciente con propuesta de acuerdo (MASC) y, si no prospera, el expediente para la junta y la reclamación del art. 21 LPH.

## Cuándo usarla
Deudas en fase «Requerimiento previo» o «Propuesta a junta».

## Entradas
- Deuda detallada (`contaplus_deudores`, `contaplus_mayor`)
- plantilla:requerimiento_pago

## Procedimiento
1. Detallar recibos pendientes (mes e importe) a la fecha de corte.
2. Proponer acuerdo (plan de pagos o condiciones) según criterio de HUM-03.
3. Generar el requerimiento (`docs_desde_plantilla`) y avisar a HUM-03 y HUM-07.
4. Sin acuerdo en plazo: punto del orden del día para aprobar la liquidación (art. 21).
5. Con la liquidación aprobada: preparar la certificación y el expediente para HUM-07.

## Salidas
- Requerimiento en Docs
- Expediente de reclamación

## Validaciones y guardarraíles
- Envío fehaciente (burofax) lo hace una persona.
- La decisión de demandar es de la junta y de HUM-07.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DOCS`
- `MCP-CONTAPLUS`

## MCP opcionales (si el agente los tiene)
- `MCP-SHEETS`
- `MCP-GMAIL`

## Nivel de riesgo
Alto: impacto económico o legal (plazos, deudas, acuerdos); revisión humana obligatoria y doble comprobación.

## Notas relacionadas
- [[DW-06-recibos-morosidad]]
- [[SK-CERTIFICADO-DEUDA]]
- [[SK-CONTROL-MOROSIDAD]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[06-morosidad-y-reclamacion]]
- [[SOP-04-morosidad]]
