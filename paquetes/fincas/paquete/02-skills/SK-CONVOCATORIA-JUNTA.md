---
id: SK-CONVOCATORIA-JUNTA
tipo: skill
nombre: Preparar la convocatoria de una junta
categoria: Juntas
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-04]
mcp_requeridos: [MCP-DOCS, MCP-SHEETS]
mcp_opcionales: [MCP-CONTAPLUS, MCP-GMAIL]
---

# SK-CONVOCATORIA-JUNTA · Preparar la convocatoria de una junta

## Descripción
Genera la convocatoria conforme al art. 16 LPH desde la plantilla, con orden del día y relación de morosos.

## Cuándo usarla
Junta ordinaria anual o extraordinaria solicitada por el presidente o por los propietarios.

## Entradas
- Juntas (ID)
- Comunidades
- Deudores de ContaPlus
- Orden del día acordado con el presidente

## Procedimiento
1. Comprobar quién convoca (presidente o promotores) y el orden del día.
2. Fijar fechas de 1ª y 2ª convocatoria y verificar la antelación (≥ 6 días en ordinaria).
3. Obtener la relación de morosos (`contaplus_deudores`): propiedad e importe.
4. Generar el documento (`docs_desde_plantilla` «convocatoria») y revisar variables pendientes.
5. Actualizar la fila de la junta con el enlace; Estado «Convocada» cuando HUM-02 apruebe.
6. Borrador del envío y fecha límite de entrega.

## Salidas
- Convocatoria en Docs
- Junta actualizada

## Validaciones y guardarraíles
- Siempre la advertencia de privación de voto (art. 15.2).
- Orden del día concreto: cada acuerdo que requiera mayoría reforzada, en punto propio.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DOCS`
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-CONTAPLUS`
- `MCP-GMAIL`

## Nivel de riesgo
Alto: impacto económico o legal (plazos, deudas, acuerdos); revisión humana obligatoria y doble comprobación.

## Notas relacionadas
- [[DW-04-juntas-actas]]
- [[SK-LIQUIDACION-EJERCICIO]]
- [[SK-NOTIFICAR-ACUERDOS]]
- [[SK-RECLAMACION-DEUDA]]
- [[SK-REDACTAR-ACTA]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
