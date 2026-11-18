---
id: SK-CONTABILIZAR-FACTURA
tipo: skill
nombre: Contabilizar facturas de proveedores
categoria: Contabilidad
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-CONTAPLUS]
mcp_opcionales: [MCP-GMAIL, MCP-SHEETS]
---

# SK-CONTABILIZAR-FACTURA · Contabilizar facturas de proveedores

## Descripción
Convierte una factura recibida en un asiento validado dentro de un lote pendiente de importar.

## Cuándo usarla
Facturas recibidas por correo (etiqueta CWP/factura) o entregadas por HUM-03.

## Entradas
- Factura (PDF)
- Proveedores
- KB-PLAN-CONTABLE

## Procedimiento
1. Extraer datos de la factura: proveedor, nº, fecha, base, IVA, retención, total, comunidad, concepto.
2. Determinar empresa, subcuenta de proveedor y de gasto.
3. Buscar duplicados (`contaplus_buscar_apuntes`).
4. Validar (`contaplus_validar_asientos`).
5. Generar lote (`contaplus_preparar_enlace`) y avisar a HUM-03.

## Salidas
- Lote SUENLACE.DAT pendiente

## Validaciones y guardarraíles
- IVA como mayor gasto.
- Retención a 47510000 solo si la factura la indica.
- Sin documento, no hay asiento.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTAPLUS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`
- `MCP-SHEETS`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-05-contabilidad]]
- [[SK-ASIENTOS-CONTAPLUS]]
- [[SK-CONCILIACION-BANCARIA]]
- [[SK-OBLIGACIONES-FISCALES]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[04-plan-contable-comunidades]]
