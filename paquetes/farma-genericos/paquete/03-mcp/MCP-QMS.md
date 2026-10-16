---
id: MCP-QMS
tipo: mcp
nombre: Sistema de Gestión de Calidad (QMS)
version: 1.0.0
estado: demo
origen: Adaptar (API REST)
agentes_autorizados:
- DW-03
- DW-04
- DW-05
- DW-06
- DW-07
- DW-14
- DW-15
- DW-16
requiere_aprobacion: si
---

# MCP-QMS · Sistema de Gestión de Calidad (QMS)

## Propósito
Desviaciones, CAPA, controles de cambio, reclamaciones y auditorías.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `desviaciones.leer` | Leer desviaciones | No |
| `desviaciones.borrador` | Borrador de desviación | No |
| `capa.borrador` | Borrador de CAPA | No |
| `cambios.leer` | Leer controles de cambio | No |
| `cambios.borrador` | Borrador de evaluación de cambio | No |
| `registro.cerrar` | Cerrar registro | Sí |

## Seguridad
- Toda llamada queda en la auditoría de Kiril.
