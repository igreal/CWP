---
id: MCP-LIMS
tipo: mcp
nombre: LIMS de laboratorio
version: 1.0.0
estado: demo
origen: Adaptar (API REST)
agentes_autorizados:
- DW-04
- DW-05
- DW-14
requiere_aprobacion: 'no'
---

# MCP-LIMS · LIMS de laboratorio

## Propósito
Resultados analíticos, especificaciones y estabilidades.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `resultados.leer` | Resultados | No |
| `especificaciones.leer` | Especificaciones | No |
| `estabilidad.leer` | Estudios de estabilidad | No |

## Seguridad
- Toda llamada queda en la auditoría de CWP.

## Notas relacionadas
- [[DW-04-desviaciones-y-capa]]
- [[DW-05-revision-de-registros-de-lote]]
- [[DW-14-resultados-de-laboratorio-y-oos]]
- [[MCP-ERP]]
- [[MCP-LITERATURA]]
- [[MCP-QMS]]
- [[MCP-RIM]]
