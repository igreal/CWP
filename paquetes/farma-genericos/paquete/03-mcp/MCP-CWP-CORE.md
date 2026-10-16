---
id: MCP-CWP-CORE
tipo: mcp
nombre: Kiril Core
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
- DW-11
- DW-12
- DW-13
- DW-14
- DW-15
- DW-16
requiere_aprobacion: 'no'
---

# MCP-CWP-CORE · Kiril Core

## Propósito
Bus de eventos, tareas y aprobaciones de Kiril.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `eventos.publicar` | Publicar evento | No |
| `tareas.*` | Tareas | No |
| `aprobaciones.solicitar` | Solicitar aprobación humana | No |

## Seguridad
- Toda llamada queda en la auditoría de Kiril.
