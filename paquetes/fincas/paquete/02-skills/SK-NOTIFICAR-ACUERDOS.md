---
id: SK-NOTIFICAR-ACUERDOS
tipo: skill
nombre: Notificar los acuerdos
categoria: Juntas
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-04]
mcp_requeridos: [MCP-GMAIL, MCP-DOCS]
mcp_opcionales: [MCP-SHEETS]
---

# SK-NOTIFICAR-ACUERDOS · Notificar los acuerdos

## Descripción
Prepara la comunicación de los acuerdos a los propietarios (ausentes incluidos) y fija los plazos.

## Cuándo usarla
Con el acta firmada.

## Entradas
- Acta firmada
- Propietarios (canal y consentimiento)

## Procedimiento
1. Resumen de acuerdos y copia del acta.
2. Borrador a propietarios con consentimiento (CCO); relación para carta de los demás.
3. Indicar a los ausentes el plazo de 30 días para manifestar discrepancia cuando aplique (art. 17.8).
4. Registrar fecha de notificación y plazo de impugnación en Juntas.

## Salidas
- Borradores de notificación
- Plazos en el registro

## Validaciones y guardarraíles
- Ausentes sin domicilio válido: tablón (art. 9.1.h) durante 3 días naturales.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-GMAIL`
- `MCP-DOCS`

## MCP opcionales (si el agente los tiene)
- `MCP-SHEETS`

## Nivel de riesgo
Alto: impacto económico o legal (plazos, deudas, acuerdos); revisión humana obligatoria y doble comprobación.

## Notas relacionadas
- [[DW-04-juntas-actas]]
- [[SK-CALCULAR-MAYORIAS]]
- [[SK-CERTIFICADO-DEUDA]]
- [[SK-LIQUIDACION-EJERCICIO]]
- [[SK-REDACTAR-ACTA]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
