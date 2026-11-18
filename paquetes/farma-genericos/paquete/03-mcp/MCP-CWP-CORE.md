---
id: MCP-CWP-CORE
tipo: mcp
nombre: CWP Core
version: 1.0.0
estado: demo
origen: Nativo CWP
agentes_autorizados:
- DW-00
- DW-01
- DW-02
- DW-03
- DW-04
- DW-05
- DW-06
- DW-07
- DW-08
- DW-09
- DW-10
- DW-11
- DW-12
- DW-13
- DW-14
- DW-15
- DW-16
requiere_aprobacion: 'no'
---

# MCP-CWP-CORE · CWP Core

## Propósito
Bus de eventos, tareas y aprobaciones de CWP.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `eventos.publicar` | Publicar evento | No |
| `tareas.*` | Tareas | No |
| `aprobaciones.solicitar` | Solicitar aprobación humana | No |

## Seguridad
- Toda llamada queda en la auditoría de CWP.

## Notas relacionadas
- [[DW-00-coordinador-de-operaciones-digitales]]
- [[DW-01-vigilancia-regulatoria]]
- [[DW-02-redactor-de-dossier-ctd]]
- [[DW-03-variaciones-y-ciclo-de-vida]]
- [[DW-04-desviaciones-y-capa]]
- [[DW-05-revision-de-registros-de-lote]]
- [[DW-06-control-de-cambios]]
- [[DW-07-documentacion-gxp-y-sops]]
- [[DW-08-recepcion-de-casos-de-farmacovigilancia]]
- [[DW-09-vigilancia-de-literatura-cientifica]]
- [[DW-10-planificacion-de-demanda-y-suministro]]
- [[DW-11-licitaciones-hospitalarias]]
- [[DW-12-precios-financiacion-y-nomenclator]]
- [[DW-13-informacion-medica]]
- [[DW-14-resultados-de-laboratorio-y-oos]]
- [[DW-15-integridad-de-datos-y-auditoria-de-ia]]
- [[DW-16-proveedores-y-cualificacion]]
- [[MCP-DMS]]
- [[MCP-QMS]]
- [[paquetes/farma-genericos/paquete/03-mcp/MCP-RAG|MCP-RAG]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
