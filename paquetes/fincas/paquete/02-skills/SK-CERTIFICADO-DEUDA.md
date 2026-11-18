---
id: SK-CERTIFICADO-DEUDA
tipo: skill
nombre: Certificado de deuda (art. 9.1.e LPH)
categoria: Recibos
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-02, DW-06]
mcp_requeridos: [MCP-CONTAPLUS, MCP-DOCS]
mcp_opcionales: [MCP-SHEETS]
---

# SK-CERTIFICADO-DEUDA · Certificado de deuda (art. 9.1.e LPH)

## Descripción
Emite el borrador del certificado del estado de deudas de una propiedad para su transmisión.

## Cuándo usarla
Solicitud de vendedor, comprador o notaría; plazo legal de 7 días naturales.

## Entradas
- Propiedad y fecha de corte
- ContaPlus
- Derramas aprobadas

## Procedimiento
1. Identificar propiedad, titular y coeficiente.
2. Obtener la deuda con `contaplus_mayor` de su subcuenta a la fecha de corte.
3. Revisar lotes pendientes y derramas aprobadas no emitidas.
4. Generar el certificado (`docs_desde_plantilla` «certificado_deuda»): ESTADO_DEUDA «se encuentra al corriente» o «adeuda las cantidades siguientes».
5. Pedir revisión a HUM-03 y Vº Bº del presidente; anotar el plazo.

## Salidas
- Certificado en Docs

## Validaciones y guardarraíles
- El despacho responde de la exactitud: doble comprobación siempre.
- Solo a solicitantes legitimados.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTAPLUS`
- `MCP-DOCS`

## MCP opcionales (si el agente los tiene)
- `MCP-SHEETS`

## Nivel de riesgo
Alto: impacto económico o legal (plazos, deudas, acuerdos); revisión humana obligatoria y doble comprobación.

## Notas relacionadas
- [[DW-02-atencion-propietario]]
- [[DW-06-recibos-morosidad]]
- [[SK-CONTROL-MOROSIDAD]]
- [[SK-LIQUIDACION-EJERCICIO]]
- [[SK-RECLAMACION-DEUDA]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[SOP-08-certificado-deuda]]
