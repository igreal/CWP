---
id: SK-HOMOLOGAR-PROVEEDOR
tipo: skill
nombre: Homologar y mantener proveedores
categoria: Proveedores
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-07]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-GMAIL]
---

# SK-HOMOLOGAR-PROVEEDOR · Homologar y mantener proveedores

## Descripción
Mantiene la ficha de proveedores: datos fiscales, contratos, certificados y valoración.

## Cuándo usarla
Alta de proveedor, renovaciones y revisión trimestral.

## Entradas
- Pestaña Proveedores

## Procedimiento
1. Comprobar CIF, datos de contacto y subcuenta de ContaPlus.
2. Pedir el certificado de estar al corriente con la AEAT (y seguro de RC para obras).
3. Anotar vencimiento de contrato y valoración tras cada trabajo.

## Salidas
- Ficha de proveedor actualizada

## Validaciones y guardarraíles
- Sin subcuenta en ContaPlus, pedir alta a HUM-03.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto en terceros.

## Notas relacionadas
- [[DW-07-proveedores-presupuestos]]
- [[SK-COMPARATIVO-PRESUPUESTOS]]
- [[paquetes/fincas/paquete/02-skills/SK-PARTE-DIARIO|SK-PARTE-DIARIO]]
- [[SK-REGISTRAR-INCIDENCIA]]
- [[SK-SOLICITAR-PRESUPUESTOS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
