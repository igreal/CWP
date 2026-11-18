---
id: MCP-ODOO
tipo: mcp
nombre: Odoo
version: 1.0.0
estado: borrador
origen: "Adaptar (JSON-RPC)"
agentes_autorizados: [DW-00, DW-11, DW-12, DW-13, DW-14, DW-15, DW-17]
requiere_aprobacion: no
---

# MCP-ODOO · Odoo

## Propósito
CRM, proyectos, presupuestos, facturación, licencias y pagos.

## Origen e implementación
- **Origen**: Adaptar (JSON-RPC)
- **Implementación sugerida**: Odoo en NAS; usuario por agente.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `crm.*` | Oportunidades | No |
| `proyectos.*` | Proyectos de cliente | No |
| `presupuestos.*` | Presupuestos | No |
| `facturas.*` | Facturas (Verifactu desde 2027) | No |
| `cobros.aplicar` | Cobros | No |
| `pagos.crear_borrador` | Pagos en borrador | No |
| `licencias_venta.crear_borrador` | Licencias de stock | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-00 · Coordinador de Producción
- DW-11 · Rendimiento y Paid Media
- DW-12 · Directorio de Centros
- DW-13 · Ejecutivo de Cuentas
- DW-14 · Comercial y Partnerships
- DW-15 · Gestor de Activos
- DW-17 · Administración y Facturación

## Skills que lo utilizan
[[SK-RESUMIR-PROYECTO]], [[SK-LICENCIAR-STOCK]], [[SK-ONBOARDING-CLIENTE]], SK-PROPUESTA-COMERCIAL, [[SK-FACTURAR-COBRAR]]

## Seguridad
- Sin capacidad de ordenar pagos.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-00-coordinador-produccion]]
- [[DW-11-rendimiento-paid-media]]
- [[DW-12-directorio-centros]]
- [[DW-13-ejecutivo-cuentas]]
- [[DW-14-comercial-partnerships]]
- [[DW-15-gestor-activos]]
- [[DW-17-administracion-facturacion]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-EMAIL|MCP-EMAIL]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
