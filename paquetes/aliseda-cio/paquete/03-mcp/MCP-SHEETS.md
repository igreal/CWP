---
id: MCP-SHEETS
tipo: mcp
nombre: Registro maestro (Google Sheets)
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-sheets:8111/sse
requiere_aprobacion: no
---

# MCP-SHEETS · Registro maestro (Google Sheets)

## Propósito
Cuaderno de control de la oficina del CIO en Google Sheets: pestañas `Presupuesto`, `Ejecucion_ION`, `Costes_Azure`, `Licencias`, `Proyectos`, `Compromisos`, `Reuniones`, `Incidentes`, `Alertas_Azure`, `Disponibilidad`.

## Origen e implementación
- **Implementación**: `mcp-servers/servers/sheets_server.py` sobre API de Google con OAuth de usuario (`google-autorizar`; credenciales en `./datos/google`).
- **Endpoint en CWP**: `http://mcp-sheets:8111/sse` (servicio `mcp-sheets`).

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `sheets_metadatos` | Pestañas y dimensión | No | read |
| `sheets_consultar` | Consultar filas con filtros | No | read |
| `sheets_leer` | Leer un rango | No | read |
| `sheets_buscar` | Buscar hojas/ficheros | No | read |
| `sheets_anexar_fila` | Anexar una fila | Sí | write |
| `sheets_actualizar_fila` | Actualizar una fila | Sí | write |
| `sheets_escribir_rango` | Escribir un rango | Sí | write |
| `sheets_crear` | Crear una hoja de cálculo | Sí | write |

## Notas relacionadas
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-JIRA|MCP-JIRA]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-AZURE|MCP-AZURE]]
