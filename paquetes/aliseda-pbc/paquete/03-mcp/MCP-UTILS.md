---
id: MCP-UTILS
tipo: mcp
nombre: Utilidades de Excel y ficheros
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-utils:8105/sse
requiere_aprobacion: no
---

# MCP-UTILS · Utilidades de Excel y ficheros

## Propósito
Leer y escribir los Excels de operaciones, carteras e incentivos, y gestionar los ficheros del área (documentación de expedientes, adjuntos).

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/utils_server.py` (FastMCP, SSE), genérico del stack CWP.
- **Endpoint en CWP**: `http://mcp-utils:8105/sse` (servicio `mcp-utils`).

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `excel_metadatos` | Hojas y dimensión de un libro | No | read |
| `excel_rango` | Leer un rango/hoja con filtros | No | read |
| `excel_validar` | Validar estructura de un Excel | No | read |
| `excel_escribir` | Escribir en un libro | Sí | write |
| `tabla_limpiar` | Normalizar una tabla | No | read |
| `fs_listar` | Listar ficheros del área | No | read |
| `fs_depositar` | Depositar un fichero | Sí | write |
| `fs_recoger` | Recoger un fichero | No | read |
| `fs_renombrar` | Renombrar un fichero | Sí | write |
| `fs_sanear_nombre` | Sanear un nombre de fichero | No | read |

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[MCP-M365]]
- [[MCP-PBC]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
