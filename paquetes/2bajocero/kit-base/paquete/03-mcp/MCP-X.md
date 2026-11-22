---
id: MCP-X
tipo: mcp
nombre: X (Twitter) del departamento
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-x:8131/sse
requiere_aprobacion: no
---

# MCP-X · X (Twitter) del departamento

## Propósito
Cuenta de X: programación de posts de texto (con imagen opcional) en cola local y estadísticas.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/x_server.py` (API v2 de X, posts directos). Token en `datos/<departamento>/credenciales/x.json` (`./cwp-mac.sh x-autorizar`, OAuth 2.0 + PKCE), renovado con el refresh token.
- **Endpoint en CWP**: `http://mcp-x:8131/sse` (servicio `mcp-x` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `x_cuenta` | Cuenta conectada: usuario, nombre y métricas públicas | No | read |
| `x_posts` | Posts recientes con me gusta, respuestas, retweets e impresiones | No | read |
| `x_cola` | Publicaciones de X en la cola local | No | read |
| `x_programar` | Programa un post de texto (≤280; imagen opcional de la carpeta de la pieza) | Sí | external |
| `x_reprogramar` | Cambia la fecha de una publicación de la cola (o libera una retenida tras pasar a modo público) | Sí | external |
| `x_cancelar` | Cancela una publicación pendiente de la cola | No | external |
| `x_sincronizar_historico` | Descarga a la BD de contenidos del departamento los posts con métricas (foto diaria) y la cola local; incremental por defecto; en segundo plano | No | write |
| `x_trabajo` | Estado de un trabajo en segundo plano de X | No | read |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- X no programa por API: la cola local publica a su hora solo en modo público; en privado queda retenida.
- Plan gratuito de la API de X: solo posts de texto y límite de escritura bajo; la subida de imágenes exige plan de pago y la tool lo explica si falla.
- Rechaza textos sin divulgación de afiliación, patrocinio o IA cuando la pieza lo requiere.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-LINKEDIN|MCP-LINKEDIN]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-PINTEREST|MCP-PINTEREST]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PUBLICAR-MULTIRRED|SK-PUBLICAR-MULTIRRED]]
