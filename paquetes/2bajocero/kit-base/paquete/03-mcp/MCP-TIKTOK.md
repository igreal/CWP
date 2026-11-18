---
id: MCP-TIKTOK
tipo: mcp
nombre: TikTok del departamento
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-tiktok:8123/sse
requiere_aprobacion: no
---

# MCP-TIKTOK · TikTok del departamento

## Propósito
Cuenta de TikTok: programación de vídeos verticales (cola local + Content Posting API) y estadísticas.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/tiktok_server.py` (Content Posting API, publicación directa con FILE_UPLOAD). Token en `datos/<departamento>/credenciales/tiktok.json` (`./cwp-mac.sh tiktok-autorizar`), renovado con el refresh token.
- **Endpoint en CWP**: `http://mcp-tiktok:8123/sse` (servicio `mcp-tiktok` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `tt_cuenta` | Cuenta conectada: nombre, opciones de privacidad permitidas, duración máxima y modo de publicación | No | read |
| `tt_videos` | Vídeos publicados con visualizaciones, me gusta, comentarios y compartidos | No | read |
| `tt_cola` | Publicaciones de TikTok en la cola local | No | read |
| `tt_estado_publicacion` | Estado de una publicación enviada a TikTok | No | read |
| `tt_programar` | Programa un vídeo vertical de la carpeta de la pieza en TikTok | Sí | external |
| `tt_reprogramar` | Cambia la fecha de una publicación de la cola (o libera una retenida tras pasar a modo público) | Sí | external |
| `tt_cancelar` | Cancela una publicación pendiente de la cola | No | external |
| `tt_sincronizar_historico` | Descarga a la BD de contenidos del departamento todos los vídeos con métricas (foto diaria) y la cola local (la API no da el texto de los comentarios); incremental por defecto; en segundo plano | No | write |
| `tt_trabajo` | Estado de un trabajo en segundo plano de TikTok | No | read |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- En modo privado (y mientras TikTok no audite la app) las publicaciones son SELF_ONLY.
- Marca `is_aigc` (contenido IA) y contenido de marca cuando corresponde.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
