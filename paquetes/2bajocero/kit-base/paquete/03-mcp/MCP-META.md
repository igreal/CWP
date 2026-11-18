---
id: MCP-META
tipo: mcp
nombre: Instagram del departamento
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-meta:8122/sse
requiere_aprobacion: no
---

# MCP-META · Instagram del departamento

## Propósito
Cuenta profesional de Instagram: programación de reels, carruseles, imágenes e historias (cola local), estadísticas y comentarios.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/meta_server.py` (API de Instagram con inicio de sesión de Instagram, graph.instagram.com). Token en `datos/<departamento>/credenciales/instagram.json` (`./cwp-mac.sh instagram-autorizar`), renovado automáticamente. Los medios se suben a WordPress para tener URL pública.
- **Endpoint en CWP**: `http://mcp-meta:8122/sse` (servicio `mcp-meta` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `ig_cuenta` | Cuenta conectada: usuario, seguidores, publicaciones y modo de publicación | No | read |
| `ig_publicaciones` | Últimas publicaciones con me gusta, comentarios y enlace | No | read |
| `ig_estadisticas_publicacion` | Estadísticas de una publicación o reel (alcance, visualizaciones, guardados, compartidos…) | No | read |
| `ig_estadisticas_cuenta` | Estadísticas de la cuenta en los últimos `dias` (máx | No | read |
| `ig_limite` | Publicaciones por API usadas en las últimas 24 h y el máximo permitido | No | read |
| `ig_cola` | Publicaciones programadas en la cola local (programada, retenida_modo_privado, publicada, error…) | No | read |
| `ig_programar` | Programa una publicación de Instagram | Sí | external |
| `ig_reprogramar` | Cambia la fecha de una publicación de la cola (también para liberar una retenida al pasar a modo público) | Sí | external |
| `ig_cancelar` | Cancela una publicación pendiente de la cola | No | external |
| `ig_comentarios` | Comentarios de una publicación con sus respuestas | No | read |
| `ig_responder_comentario` | Responde a un comentario como la cuenta | Sí | external |
| `ig_sincronizar_historico` | Descarga a la BD de contenidos del departamento todas las publicaciones y reels con métricas (foto diaria), comentarios con respuestas y la cola local; incremental por defecto; en segundo plano | No | write |
| `ig_trabajo` | Estado de un trabajo en segundo plano de Instagram | No | read |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Instagram no programa por API: la cola local publica a su hora solo en modo público; en privado queda retenida.
- Rechaza pies de foto sin divulgación de afiliación, patrocinio o IA cuando la pieza lo requiere.
- Límite de la plataforma: 100 publicaciones por API cada 24 h (`ig_limite`).
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
