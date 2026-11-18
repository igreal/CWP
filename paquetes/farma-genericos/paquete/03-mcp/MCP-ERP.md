---
id: MCP-ERP
tipo: mcp
nombre: ERP (SAP S/4HANA)
version: 1.0.0
estado: demo
origen: Adaptar (OData)
agentes_autorizados:
- DW-04
- DW-05
- DW-10
- DW-11
- DW-12
- DW-16
requiere_aprobacion: si
---

# MCP-ERP · ERP (SAP S/4HANA)

## Propósito
Lotes, stock, órdenes de fabricación y compras, precios.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `lotes.leer` | Registros de lote y genealogía | No |
| `stock.leer` | Stock y caducidades | No |
| `ordenes.borrador` | Órdenes de fabricación/compra en borrador | No |
| `precios.leer` | Precios y condiciones | No |
| `lote.liberar` | Cambiar estado de lote | Sí |

## Seguridad
- Toda llamada queda en la auditoría de CWP.

## Notas relacionadas
- [[DW-04-desviaciones-y-capa]]
- [[DW-05-revision-de-registros-de-lote]]
- [[DW-10-planificacion-de-demanda-y-suministro]]
- [[DW-11-licitaciones-hospitalarias]]
- [[DW-12-precios-financiacion-y-nomenclator]]
- [[DW-16-proveedores-y-cualificacion]]
- [[paquetes/farma-genericos/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[MCP-DMS]]
- [[MCP-LIMS]]
- [[paquetes/farma-genericos/paquete/03-mcp/MCP-RAG|MCP-RAG]]
