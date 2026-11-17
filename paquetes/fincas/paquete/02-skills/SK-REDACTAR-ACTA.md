---
id: SK-REDACTAR-ACTA
tipo: skill
nombre: Redactar el acta de una junta
categoria: Juntas
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-04]
mcp_requeridos: [MCP-DOCS]
mcp_opcionales: [MCP-SHEETS]
---

# SK-REDACTAR-ACTA · Redactar el acta de una junta

## Descripción
Redacta el borrador del acta con el contenido del art. 19 LPH a partir de las notas de la junta.

## Cuándo usarla
Tras cada junta, con las notas o grabación transcrita aportadas por quien asistió.

## Entradas
- Notas de la junta
- Convocatoria
- Cálculo de mayorías

## Procedimiento
1. Comprobar datos: fecha, lugar, convocatoria (1ª/2ª), autor de la convocatoria.
2. Relación de asistentes y representados con cuotas.
3. Por punto del orden del día: deliberación resumida, votación y acuerdo con mayoría.
4. Generar con `docs_desde_plantilla` «acta».
5. Actualizar la junta: Estado «Acta en firma» y enlace.
6. Recordar el cierre con firmas en ≤ 10 días naturales.

## Salidas
- Borrador del acta

## Validaciones y guardarraíles
- No inventar intervenciones ni votos.
- Nombres de quienes votan en contra cuando sea relevante para impugnaciones.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DOCS`

## MCP opcionales (si el agente los tiene)
- `MCP-SHEETS`

## Nivel de riesgo
Alto: impacto económico o legal (plazos, deudas, acuerdos); revisión humana obligatoria y doble comprobación.

## Notas relacionadas
- [[DW-04-juntas-actas]]
- [[SK-CALCULAR-MAYORIAS]]
- [[SK-CONVOCATORIA-JUNTA]]
- [[SK-LIQUIDACION-EJERCICIO]]
- [[SK-NOTIFICAR-ACUERDOS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
