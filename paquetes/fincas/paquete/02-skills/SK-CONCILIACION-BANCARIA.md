---
id: SK-CONCILIACION-BANCARIA
tipo: skill
nombre: Conciliación bancaria mensual
categoria: Contabilidad
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-CONTAPLUS]
mcp_opcionales: []
---

# SK-CONCILIACION-BANCARIA · Conciliación bancaria mensual

## Descripción
Compara el extracto bancario del mes con el mayor de bancos y propone los asientos que faltan.

## Cuándo usarla
Primeros días de cada mes, por comunidad.

## Entradas
- Extracto bancario (fichero o datos aportados)
- Mayor 57200001

## Procedimiento
1. Obtener el mayor del mes (`contaplus_mayor`).
2. Casar movimientos por importe y fecha (± 3 días).
3. Listar diferencias: cobros de recibos, devoluciones, comisiones, pagos no contabilizados.
4. Proponer asientos (cobro a la 430 del propietario identificado; si no se identifica, 55500000 con explicación).
5. Validar y generar lote de conciliación.

## Salidas
- Informe de conciliación
- Lote de asientos

## Validaciones y guardarraíles
- Saldo final conciliado = saldo del extracto (o diferencias explicadas).
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTAPLUS`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-05-contabilidad]]
- [[SK-ASIENTOS-CONTAPLUS]]
- [[SK-CONTABILIZAR-FACTURA]]
- [[SK-INFORME-PRESIDENTE]]
- [[SK-REPARTO-DERRAMA]]
- [[MCP-CONTAPLUS]]
