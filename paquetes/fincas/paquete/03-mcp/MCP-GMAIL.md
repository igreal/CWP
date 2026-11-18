---
id: MCP-GMAIL
tipo: mcp
nombre: Gmail del despacho
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-gmail:8110/sse
requiere_aprobacion: no
---

# MCP-GMAIL · Gmail del despacho

## Propósito
Buzón de correo del despacho en Gmail: leer, buscar, clasificar con etiquetas CWP/…, descargar adjuntos y dejar borradores para revisión humana.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/gmail_server.py` (FastMCP, SSE) sobre la API de Gmail con OAuth de usuario (`google-autorizar`).
- **Endpoint en CWP**: `http://mcp-gmail:8110/sse` (servicio `mcp-gmail` del docker-compose).

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `gmail_buscar` | Buscar mensajes con la sintaxis de Gmail (in:inbox is:unread, from:, label:CWP/…) | No | read |
| `gmail_leer` | Leer un mensaje: cabeceras, texto y adjuntos | No | read |
| `gmail_hilo` | Leer una conversación completa | No | read |
| `gmail_etiquetas` | Listar etiquetas | No | read |
| `gmail_adjunto` | Descargar un adjunto como fichero del ciclo | No | read |
| `gmail_estado` | Comprobar la conexión y la cuenta | No | read |
| `gmail_crear_borrador` | Crear un borrador (nuevo o respuesta en el hilo). No envía | Sí | external |
| `gmail_etiquetar` | Añadir o quitar etiquetas CWP/… y marcar como leído. No borra ni archiva | Sí | external |
| `gmail_enviar` | Enviar un correo. No se concede a ningún agente | Sí | external |

`read` = lectura (la cubre «todas las de lectura»); `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco).

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Token OAuth en el volumen `google_auth` (solo lectura para el resto de servicios).
- No existe tool de borrado ni de reenvío; papelera y spam bloqueados.
- `gmail_enviar` solo con concesión expresa de HUM-06 y aprobación humana en el ciclo.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
