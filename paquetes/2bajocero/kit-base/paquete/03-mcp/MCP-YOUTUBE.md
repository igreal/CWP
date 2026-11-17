---
id: MCP-YOUTUBE
tipo: mcp
nombre: YouTube del departamento
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-youtube:8121/sse
requiere_aprobacion: no
---

# MCP-YOUTUBE · YouTube del departamento

## Propósito
Canal de YouTube del departamento: subida de vídeos y Shorts (privados y programados), miniaturas, metadatos, comentarios, investigación de vídeos y YouTube Analytics.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/youtube_server.py` (YouTube Data API v3 y YouTube Analytics API v2) con el perfil OAuth «medios» (`./cwp-mac.sh google-autorizar-medios`). Las subidas son trabajos en segundo plano.
- **Endpoint en CWP**: `http://mcp-youtube:8121/sse` (servicio `mcp-youtube` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `yt_canal` | Canal autorizado: nombre, suscriptores, vídeos y visualizaciones totales | No | read |
| `yt_videos` | Últimos vídeos del canal (incluidos privados y programados) con estado y estadísticas | No | read |
| `yt_buscar` | Investigación: vídeos de YouTube sobre un tema (otros canales), ordenados por visualizaciones en los últimos `dias` | No | read |
| `yt_analitica` | YouTube Analytics del canal | No | read |
| `yt_comentarios` | Comentarios recientes de un vídeo o de todo el canal | No | read |
| `yt_trabajo` | Estado de una subida (espera hasta 100 s si sigue en curso) | No | read |
| `yt_subir_video` | Sube un vídeo de la carpeta de la pieza (video-youtube.mp4 o short.mp4) como PRIVADO y, en modo público, programado para publicar_en (ISO 8601) | Sí | external |
| `yt_actualizar_video` | Cambia título, descripción, etiquetas o fecha de publicación de un vídeo propio | Sí | external |
| `yt_subir_miniatura` | Miniatura personalizada (1280×720, < 2 MB) desde la carpeta de la pieza | No | external |
| `yt_responder_comentario` | Responde a un comentario como el canal | Sí | external |
| `yt_comentar` | Comentario del canal en un vídeo propio (p. ej. enlaces y divulgación) | Sí | external |
| `yt_sincronizar_historico` | Descarga a la BD de contenidos del departamento todos los vídeos y shorts (cualquier estado) con métricas (foto diaria) y los comentarios del canal con respuestas; incremental por defecto; en segundo plano | No | write |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Los vídeos se suben siempre privados; en modo público llevan `publishAt` y YouTube los publica a su hora.
- Declara contenido sintético (`containsSyntheticMedia`) y promoción pagada cuando corresponde.
- Rechaza descripciones con enlaces de afiliado sin divulgación.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
