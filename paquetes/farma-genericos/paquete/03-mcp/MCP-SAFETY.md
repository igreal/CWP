---
id: MCP-SAFETY
tipo: mcp
nombre: Base de datos de seguridad
version: 1.0.0
estado: demo
origen: Adaptar (E2B R3)
agentes_autorizados:
- DW-08
- DW-09
- DW-13
requiere_aprobacion: si
---

# MCP-SAFETY · Base de datos de seguridad

## Propósito
Casos de farmacovigilancia (ICSR).

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `casos.leer` | Leer casos | No |
| `casos.borrador` | Crear caso en borrador | No |
| `casos.enviar` | Enviar a EudraVigilance | Sí |

## Seguridad
- Toda llamada queda en la auditoría de CWP.

## Notas relacionadas
- [[DW-08-recepcion-de-casos-de-farmacovigilancia]]
- [[DW-09-vigilancia-de-literatura-cientifica]]
- [[DW-13-informacion-medica]]
- [[MCP-DMS]]
- [[paquetes/farma-genericos/paquete/03-mcp/MCP-EMAIL|MCP-EMAIL]]
- [[MCP-LITERATURA]]
- [[paquetes/farma-genericos/paquete/03-mcp/MCP-RAG|MCP-RAG]]
