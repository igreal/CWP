---
id: MCP-DMS
tipo: mcp
nombre: Gestión documental GxP
version: 1.0.0
estado: demo
origen: Adaptar (CMIS)
agentes_autorizados:
- DW-02
- DW-05
- DW-07
- DW-11
- DW-15
- DW-16
requiere_aprobacion: 'no'
---

# MCP-DMS · Gestión documental GxP

## Propósito
SOPs, registros maestros, informes y certificados.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `documentos.leer` | Leer documentos vigentes | No |
| `documentos.borrador` | Crear borrador de versión | No |
| `formacion.leer` | Matriz de formación | No |

## Seguridad
- Toda llamada queda en la auditoría de CWP.

## Notas relacionadas
- [[DW-02-redactor-de-dossier-ctd]]
- [[DW-05-revision-de-registros-de-lote]]
- [[DW-07-documentacion-gxp-y-sops]]
- [[DW-11-licitaciones-hospitalarias]]
- [[DW-15-integridad-de-datos-y-auditoria-de-ia]]
- [[DW-16-proveedores-y-cualificacion]]
- [[MCP-QMS]]
- [[paquetes/farma-genericos/paquete/03-mcp/MCP-RAG|MCP-RAG]]
- [[MCP-RIM]]
- [[MCP-SAFETY]]
