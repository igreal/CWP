---
id: SK-FACTURAR-COBRAR
tipo: skill
nombre: Facturar y cobrar
categoria: Negocio
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-17]
mcp_requeridos: [MCP-ODOO]
mcp_opcionales: [MCP-EMAIL]
---

# SK-FACTURAR-COBRAR · Facturar y cobrar

## Descripción
Emite facturas y gestiona cobros y pagos en borrador.

## Cuándo usarla
Cuando un agente autorizado (DW-17) necesite: emite facturas y gestiona cobros y pagos en borrador.

## Entradas
- Contratos, hitos, licencias, publicidad

## Procedimiento
1. Generar facturas del periodo.
2. Enviar.
3. Aplicar cobros.
4. Recordatorios +7/+15/+30.
5. Pagos a colaboradores en borrador.

## Salidas
- Facturas y estado de cobros

## Validaciones y guardarraíles
- Verifactu desde 1/01/2027 para la sociedad.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-ODOO`

## MCP opcionales (si el agente los tiene)
- `MCP-EMAIL`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-17-administracion-facturacion]]
- [[SK-LICENCIAR-STOCK]]
- [[SK-ONBOARDING-CLIENTE]]
- [[paquetes/subacuatico/paquete/02-skills/SK-PROPUESTA-COMERCIAL|SK-PROPUESTA-COMERCIAL]]
- [[SK-TRADUCIR-ADAPTAR]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-EMAIL|MCP-EMAIL]]
- [[MCP-ODOO]]
