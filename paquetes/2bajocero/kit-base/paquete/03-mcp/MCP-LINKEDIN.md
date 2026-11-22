---
id: MCP-LINKEDIN
tipo: mcp
nombre: LinkedIn del departamento
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-linkedin:8132/sse
requiere_aprobacion: no
---

# MCP-LINKEDIN · LinkedIn del departamento

## Propósito
Perfil de LinkedIn: programación de posts de texto (imagen o ficha de artículo opcional) en cola local y listado del histórico.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/linkedin_server.py` (Posts API `/rest`, OpenID + `w_member_social`). Token en `datos/<departamento>/credenciales/linkedin.json` (`./cwp-mac.sh linkedin-autorizar`); dura ~60 días y se renueva si LinkedIn da refresh token.
- **Endpoint en CWP**: `http://mcp-linkedin:8132/sse` (servicio `mcp-linkedin` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `li_cuenta` | Cuenta conectada: nombre, correo y modo de publicación | No | read |
| `li_posts` | Posts recientes del perfil con texto y fecha | No | read |
| `li_cola` | Publicaciones de LinkedIn en la cola local | No | read |
| `li_programar` | Programa un post (≤3.000; imagen o enlace-artículo opcional) | Sí | external |
| `li_reprogramar` | Cambia la fecha de una publicación de la cola (o libera una retenida tras pasar a modo público) | Sí | external |
| `li_cancelar` | Cancela una publicación pendiente de la cola | No | external |
| `li_sincronizar_historico` | Descarga a la BD de contenidos del departamento los posts del perfil y la cola local; incremental por defecto; en segundo plano | No | write |
| `li_trabajo` | Estado de un trabajo en segundo plano de LinkedIn | No | read |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- LinkedIn no programa por API: la cola local publica a su hora solo en modo público; en privado queda retenida.
- Publica en el **perfil** de la persona que autoriza (`w_member_social`); para una página de empresa hace falta `w_organization_social` y el producto Community Management.
- La API no expone métricas de posts del perfil en este scope: el histórico trae texto, enlace y fecha.
- Rechaza textos sin divulgación de afiliación, patrocinio o IA cuando la pieza lo requiere.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-X|MCP-X]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-PINTEREST|MCP-PINTEREST]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PUBLICAR-MULTIRRED|SK-PUBLICAR-MULTIRRED]]
