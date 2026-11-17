---
id: MCP-DOCS
tipo: mcp
nombre: Documentos (Google Docs)
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-docs:8112/sse
requiere_aprobacion: no
---

# MCP-DOCS · Documentos (Google Docs)

## Propósito
Dictámenes, informes de examen, memoria anual, autoevaluación del riesgo y plan de formación desde las plantillas del área; documentación compartida con negocio.

## Origen e implementación
- **Implementación**: `mcp-servers/servers/docs_server.py` sobre API de Google Docs/Drive (mismo OAuth).
- **Endpoint en CWP**: `http://mcp-docs:8112/sse` (servicio `mcp-docs`).

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `docs_buscar` | Buscar documentos | No | read |
| `docs_leer` | Leer un documento | No | read |
| `docs_desde_plantilla` | Crear documento desde plantilla | Sí | write |
| `docs_crear` | Crear documento | Sí | write |
| `docs_anexar` | Anexar contenido | Sí | write |
| `docs_exportar_pdf` | Exportar a PDF | No | read |

## Notas relacionadas
- [[MCP-M365]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[MCP-UTILS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
