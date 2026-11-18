---
id: MCP-GMAIL
tipo: mcp
nombre: Gmail del departamento (marcas y alianzas)
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-gmail:8110/sse
requiere_aprobacion: no
---

# MCP-GMAIL · Gmail del departamento (marcas y alianzas)

## Propósito
Buzón del departamento para propuestas de marcas, agencias y redes de afiliación: leer, buscar, etiquetar bajo CWP/… y dejar borradores de respuesta para revisión humana.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/gmail_server.py` (OAuth de usuario, `google-autorizar`).
- **Endpoint en CWP**: `http://mcp-gmail:8110/sse` (servicio `mcp-gmail` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `gmail_buscar` | Busca mensajes con la sintaxis de Gmail (p. ej. «in:inbox is:unread», «from:presidente@x.es newer_than:7d», «label:CWP/incidencias») | No | read |
| `gmail_leer` | Lee un mensaje completo: cabeceras, cuerpo en texto y lista de adjuntos (adjunto_id para gmail_adjunto) | No | read |
| `gmail_hilo` | Lee una conversación completa (todos los mensajes del hilo, en orden), para responder con contexto | No | read |
| `gmail_etiquetas` | Lista las etiquetas del buzón (las de CWP empiezan por «CWP/») | No | read |
| `gmail_adjunto` | Descarga un adjunto (factura, presupuesto, parte) y lo registra como fichero del ciclo o de la conversación | No | read |
| `gmail_crear_borrador` | Deja un BORRADOR en Gmail (no se envía) | No | external |
| `gmail_etiquetar` | Clasifica un mensaje: añade/quita etiquetas (separadas por coma; se crean bajo «CWP/» si no existen) y opcionalmente lo marca como leído | No | external |
| `gmail_enviar` | ENVÍA un correo desde el buzón del despacho | Sí | external |
| `gmail_estado` | Comprueba la conexión: cuenta autorizada, total de mensajes y alias de recursos configurados | No | read |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- `gmail_enviar` no se concede a ningún agente: las personas envían.
- Ni borrado ni archivado.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
