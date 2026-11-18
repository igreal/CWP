---
id: SK-SOLICITAR-PRESUPUESTOS
tipo: skill
nombre: Solicitar presupuestos
categoria: Proveedores
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-07]
mcp_requeridos: [MCP-GMAIL, MCP-SHEETS]
mcp_opcionales: []
---

# SK-SOLICITAR-PRESUPUESTOS · Solicitar presupuestos

## Descripción
Pide presupuestos a tres proveedores homologados con un pliego común.

## Cuándo usarla
Reparaciones sin proveedor con contrato, obras, renovación de contratos.

## Entradas
- Incidencia u obra
- Proveedores

## Procedimiento
1. Redactar el pliego: alcance, ubicación, acceso, plazo, referencia PRE-…, datos de facturación.
2. Elegir tres proveedores del servicio con valoración ≥ 3.
3. Registrar cada solicitud en Presupuestos (Estado «Solicitado»).
4. Borrador individual a cada proveedor.

## Salidas
- Solicitudes en borrador
- Filas en Presupuestos

## Validaciones y guardarraíles
- Un correo por proveedor (nunca en copia).
- Sin precios de otros proveedores.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-GMAIL`
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-07-proveedores-presupuestos]]
- [[SK-COMPARATIVO-PRESUPUESTOS]]
- [[SK-COMUNICADO-VECINOS]]
- [[SK-GESTIONAR-INCIDENCIA]]
- [[SK-HOMOLOGAR-PROVEEDOR]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
