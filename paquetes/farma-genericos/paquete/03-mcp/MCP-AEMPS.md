---
id: MCP-AEMPS
tipo: mcp
nombre: AEMPS · CIMA y Nomenclátor
version: 1.0.0
estado: demo
origen: Público (API CIMA)
agentes_autorizados:
- DW-01
- DW-10
- DW-12
- DW-13
requiere_aprobacion: 'no'
---

# MCP-AEMPS · AEMPS · CIMA y Nomenclátor

## Propósito
Fichas técnicas, prospectos, problemas de suministro y Nomenclátor.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `cima.buscar` | Buscar medicamentos | No |
| `cima.ficha` | Ficha técnica y prospecto | No |
| `suministro.leer` | Problemas de suministro | No |
| `nomenclator.leer` | Nomenclátor | No |

## Seguridad
- Toda llamada queda en la auditoría de Kiril.
