---
id: MCP-RAG
tipo: mcp
nombre: Base de conocimiento
version: 1.0.0
estado: demo
origen: Nativo Kiril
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
- DW-12
- DW-13
- DW-14
- DW-15
- DW-16
requiere_aprobacion: 'no'
---

# MCP-RAG · Base de conocimiento

## Propósito
Búsqueda semántica en la base de conocimiento y SOPs.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `kb.buscar` | Buscar en conocimiento | No |
| `kb.leer` | Leer documento | No |

## Seguridad
- Toda llamada queda en la auditoría de Kiril.
