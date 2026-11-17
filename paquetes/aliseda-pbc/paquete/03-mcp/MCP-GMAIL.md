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
Buzón de comunicaciones del área: consultas de negocio, documentación de clientes, comunicaciones internas de sospecha, requerimientos. Lectura, clasificación con etiquetas CWP/… y borradores.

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
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[MCP-M365]]
- [[MCP-UTILS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
