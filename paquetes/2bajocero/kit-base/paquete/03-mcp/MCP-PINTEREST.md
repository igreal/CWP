---
id: MCP-PINTEREST
tipo: mcp
nombre: Pinterest del departamento
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-pinterest:8133/sse
requiere_aprobacion: no
---

# MCP-PINTEREST · Pinterest del departamento

## Propósito
Cuenta de Pinterest: programación de pines (imagen + enlace) en cola local, tableros y histórico de pines.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/pinterest_server.py` (API v5). Token en `datos/<departamento>/credenciales/pinterest.json` (`./cwp-mac.sh pinterest-autorizar`), renovado con el refresh token. Las imágenes se suben a WordPress para tener URL pública (mismo mecanismo que MCP-META).
- **Endpoint en CWP**: `http://mcp-pinterest:8133/sse` (servicio `mcp-pinterest` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `pn_cuenta` | Cuenta conectada: usuario, seguidores y tablero por defecto | No | read |
| `pn_tableros` | Tableros de la cuenta con su id | No | read |
| `pn_pines` | Pines recientes con título, tablero y enlace | No | read |
| `pn_cola` | Pines en la cola local | No | read |
| `pn_programar` | Programa un pin (título ≤100, descripción ≤500; imagen obligatoria de la pieza o URL https; tablero y enlace opcionales) | Sí | external |
| `pn_reprogramar` | Cambia la fecha de un pin de la cola (o libera una retenida tras pasar a modo público) | Sí | external |
| `pn_cancelar` | Cancela un pin pendiente de la cola | No | external |
| `pn_sincronizar_historico` | Descarga a la BD de contenidos del departamento los pines con tablero, enlace y fecha, y la cola local; incremental por defecto; en segundo plano | No | write |
| `pn_trabajo` | Estado de un trabajo en segundo plano de Pinterest | No | read |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Pinterest no programa por API en el plan estándar: la cola local publica a su hora solo en modo público; en privado queda retenida.
- Todo pin lleva imagen obligatoria; sin imagen la tool rechaza la programación.
- Rechaza textos sin divulgación de afiliación, patrocinio o IA cuando la pieza lo requiere.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-X|MCP-X]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-LINKEDIN|MCP-LINKEDIN]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PUBLICAR-MULTIRRED|SK-PUBLICAR-MULTIRRED]]
