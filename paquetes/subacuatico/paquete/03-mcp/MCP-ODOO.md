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
SK-RESUMIR-PROYECTO, SK-LICENCIAR-STOCK, SK-ONBOARDING-CLIENTE, SK-PROPUESTA-COMERCIAL, SK-FACTURAR-COBRAR

## Seguridad
- Sin capacidad de ordenar pagos.
- Toda llamada se registra en la auditoría de Kiril con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.
