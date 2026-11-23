---
id: MCP-M365
tipo: mcp
nombre: Microsoft 365 corporativo
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-m365:8114/sse
requiere_aprobacion: no
---

# MCP-M365 · Microsoft 365 corporativo

## Propósito
Correo y SharePoint corporativos de Aliseda: buzón autorizado de la oficina del CIO y documentación en sitios de SharePoint (actas, dosieres, materiales de comité).

## Origen e implementación
- **Implementación**: `mcp-servers/servers/m365_server.py` sobre Microsoft Graph; las credenciales (buzones y sitios permitidos) se inyectan por empresa desde CWP.
- **Endpoint en CWP**: `http://mcp-m365:8114/sse` (servicio `mcp-m365`).

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `m365_correo_buscar` | Buscar correos en un buzón permitido | No | read |
| `m365_correo_leer` | Leer un correo | No | read |
| `m365_adjuntos` | Listar adjuntos de un correo | No | read |
| `m365_fichero_buscar` | Buscar ficheros en un sitio SharePoint | No | read |
| `m365_correo_borrador` | Crear borrador en el buzón (no envía) | Sí | external |

## Notas relacionadas
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-JIRA|MCP-JIRA]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-AZURE|MCP-AZURE]]
