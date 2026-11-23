---
id: MCP-JIRA
tipo: mcp
nombre: Jira (proyectos e incidencias)
version: 1.0.0
estado: activo
origen: "Propio (mcp-servers)"
requiere_aprobacion: no
---

# MCP-JIRA · Jira (proyectos e incidencias)

## Propósito
Fuente de verdad de los proyectos e incidencias de la dirección IT: estado de hitos, issues bloqueados, vencidos y tendencia de tickets. En esta oficina Jira es **solo lectura**: crear, comentar o transicionar lo hace una persona.

## Origen e implementación
- **Implementación**: servidor propio `mcp-servers/servers/jira_server.py` (FastMCP, SSE) sobre la API REST de Jira con las credenciales `JIRA_*` del entorno.
- **Servicio**: `mcp-jira` del docker-compose (puerto 8115); se activa poniendo su endpoint en `config.yaml → mcp_endpoints`.

## Tools

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `jira_buscar` | Buscar issues con JQL (proyecto, estado, fechas, texto) | No | read |
| `jira_incidencia` | Detalle completo de un issue por su clave | No | read |
| `jira_crear_issue` | Crear un issue — **no se concede a ningún agente** | Sí | external |
| `jira_comentar` | Comentar en un issue — **no se concede a ningún agente** | Sí | external |
| `jira_transicionar` | Cambiar el estado de un issue — **no se concede a ningún agente** | Sí | external |

## JQL de referencia

| Uso | JQL |
|---|---|
| Proyectos/hitos activos | `project = IT AND type = Epic AND statusCategory != Done ORDER BY dueDate` |
| Issues bloqueados | `project = IT AND status = Bloqueado ORDER BY updated` |
| Issues vencidos | `project = IT AND duedate < now() AND statusCategory != Done ORDER BY duedate` |
| Hitos próximos (30 d) | `project = IT AND type = Epic AND duedate <= 30d AND statusCategory != Done` |
| Sin actualizar (> 14 d) | `project = IT AND statusCategory != Done AND updated <= -14d` |
| Incidentes abiertos | `project = IT AND type = Incidente AND statusCategory != Done ORDER BY priority DESC, created` |
| Incidentes críticos | `project = IT AND type = Incidente AND priority in (Highest, High) AND statusCategory != Done` |
| Tickets de la semana | `project = IT AND created >= -7d ORDER BY created DESC` |

Ajustar `project = IT` a las claves reales de los proyectos de la dirección.

## Notas relacionadas
- [[DW-01-pmo-proyectos]]
- [[DW-03-ops-control-sistemas]]
- [[SK-ESTADO-PROYECTO]]
- [[SK-CONTROL-SISTEMAS]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-AZURE|MCP-AZURE]]
