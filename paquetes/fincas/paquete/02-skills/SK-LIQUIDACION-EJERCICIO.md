---
id: SK-LIQUIDACION-EJERCICIO
tipo: skill
nombre: Liquidación del ejercicio
categoria: Informes
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-09]
mcp_requeridos: [MCP-CONTAPLUS, MCP-DOCS]
mcp_opcionales: [MCP-SHEETS]
---

# SK-LIQUIDACION-EJERCICIO · Liquidación del ejercicio

## Descripción
Prepara las cuentas anuales de la comunidad para su aprobación en la junta ordinaria.

## Cuándo usarla
Al cierre del ejercicio, antes de la convocatoria de la junta ordinaria.

## Entradas
- Saldos y mayores del ejercicio

## Procedimiento
1. Gastos por partidas (grupo 6) e ingresos (grupo 7).
2. Resultado y aplicación.
3. Fondo de reserva: saldo, dotación y aplicaciones.
4. Deuda por propiedad para su aprobación (art. 21 LPH).
5. Comprobar cuadre.
6. Documento para la junta.

## Salidas
- Liquidación en Docs

## Validaciones y guardarraíles
- Sumas iguales a ContaPlus al céntimo.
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
- [[DW-09-informes-cierre]]
- [[SK-CERTIFICADO-DEUDA]]
- [[SK-OBLIGACIONES-FISCALES]]
- [[SK-PRESUPUESTO-ANUAL]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[SOP-06-cierre-ejercicio]]
