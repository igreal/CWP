---
id: MCP-GMAIL
tipo: mcp
nombre: Buzón del área (Gmail)
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-gmail:8110/sse
requiere_aprobacion: no
---

# MCP-GMAIL · Buzón del área (Gmail)

## Propósito
Buzón de la oficina del CIO: convocatorias de reunión, adjuntos (notas, exportaciones), avisos de proveedores. Lectura, clasificación con etiquetas CWP/… y borradores — `gmail_enviar` no se concede a ningún agente.

## Origen e implementación
- **Implementación**: `mcp-servers/servers/gmail_server.py` sobre API de Gmail (mismo OAuth).
- **Endpoint en CWP**: `http://mcp-gmail:8110/sse` (servicio `mcp-gmail`).

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `gmail_buscar` | Buscar mensajes | No | read |
| `gmail_leer` | Leer un mensaje | No | read |
| `gmail_hilo` | Leer una conversación | No | read |
| `gmail_etiquetas` | Listar etiquetas | No | read |
| `gmail_adjunto` | Descargar un adjunto | No | read |
| `gmail_estado` | Comprobar la conexión | No | read |
| `gmail_crear_borrador` | Crear borrador (nunca envía) | Sí | external |
| `gmail_etiquetar` | Etiquetar / marcar leído | Sí | external |
| `gmail_enviar` | Enviar correo — no se concede a ningún agente | Sí | external |

## Notas relacionadas
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-JIRA|MCP-JIRA]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-AZURE|MCP-AZURE]]
