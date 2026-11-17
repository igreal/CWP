---
id: SK-OBLIGACIONES-FISCALES
tipo: skill
nombre: Preparar obligaciones fiscales de la comunidad
categoria: Contabilidad
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-05]
mcp_requeridos: [MCP-CONTAPLUS]
mcp_opcionales: [MCP-SHEETS]
---

# SK-OBLIGACIONES-FISCALES · Preparar obligaciones fiscales de la comunidad

## Descripción
Prepara los datos de los modelos 111, 190, 347 y 184 de cada comunidad para que HUM-03 los presente.

## Cuándo usarla
Según el calendario fiscal (`KB-FISCALIDAD`).

## Entradas
- Diario y saldos de ContaPlus
- Proveedores (CIF)

## Procedimiento
1. 111: sumar retenciones del trimestre (47510000) por perceptor.
2. 347: total anual por proveedor (400…) y comprobar el umbral de 3.005,06 € y las exclusiones.
3. 184: rentas de elementos comunes y reparto por coeficientes, si las hay.
4. Entregar tabla y observaciones a HUM-03.

## Salidas
- Tablas de preparación de modelos

## Validaciones y guardarraíles
- ⚠ verificar exclusiones y plazos vigentes.
- No presentar nada: lo hace HUM-03.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTAPLUS`

## MCP opcionales (si el agente los tiene)
- `MCP-SHEETS`

## Nivel de riesgo
Alto: impacto económico o legal (plazos, deudas, acuerdos); revisión humana obligatoria y doble comprobación.

## Notas relacionadas
- [[DW-05-contabilidad]]
- [[SK-CERTIFICADO-DEUDA]]
- [[SK-CONTROL-MOROSIDAD]]
- [[SK-LIQUIDACION-EJERCICIO]]
- [[SK-NOTIFICAR-ACUERDOS]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
