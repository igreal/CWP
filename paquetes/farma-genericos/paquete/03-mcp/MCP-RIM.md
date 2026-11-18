---
id: MCP-RIM
tipo: mcp
nombre: Registros (RIM)
version: 1.0.0
estado: demo
origen: Adaptar (API REST)
agentes_autorizados:
- DW-02
- DW-03
- DW-06
requiere_aprobacion: 'no'
---

# MCP-RIM · Registros (RIM)

## Propósito
Autorizaciones, variaciones, compromisos y dossieres por producto y mercado.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `autorizaciones.leer` | Autorizaciones | No |
| `variaciones.*` | Variaciones | No |
| `dossier.leer` | Dossier CTD | No |

## Seguridad
- Toda llamada queda en la auditoría de CWP.

## Notas relacionadas
- [[DW-02-redactor-de-dossier-ctd]]
- [[DW-03-variaciones-y-ciclo-de-vida]]
- [[DW-06-control-de-cambios]]
- [[MCP-DMS]]
- [[MCP-LIMS]]
- [[MCP-LITERATURA]]
- [[MCP-QMS]]
