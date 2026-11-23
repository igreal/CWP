---
id: MCP-AZURE
tipo: mcp
nombre: Microsoft Azure (costes y salud)
version: 1.0.0
estado: pendiente
origen: "Propuesto (por construir)"
requiere_aprobacion: no
---

# MCP-AZURE · Microsoft Azure (costes y salud)

## Propósito
Costes, presupuestos, recursos y alertas de la suscripción Azure corporativa: alimenta el control presupuestario de DW-02 y la vigilancia de sistemas de DW-03. **Propuesto, pendiente de construir**: hasta entonces los datos entran por exportación a las pestañas `Costes_Azure` y `Alertas_Azure` del cuaderno de control.

## Origen e implementación
- **Implementación**: por construir. Propuesta: servidor propio `mcp-servers/servers/azure_server.py` (FastMCP, SSE) sobre Azure Cost Management API, Azure Resource Graph y Azure Monitor, con service principal por empresa.
- **Endpoint previsto**: `http://mcp-azure:8140/sse` (servicio `mcp-azure` del docker-compose); sin endpoint mientras no exista — queda «pendiente» en la carga.

## Tools (propuesta)

| Tool | Descripción | Token de aprobación humana | Gobierno |
|---|---|---|---|
| `azure_costes` | Coste real y previsto por período/servicio/grupo de recursos | No | read |
| `azure_presupuestos` | Presupuestos configurados y su % de consumo | No | read |
| `azure_recursos` | Inventario de recursos por tipo y grupo | No | read |
| `azure_alertas` | Alertas activas de Azure Monitor | No | read |
| `azure_salud_recursos` | Estado de salud de recursos críticos | No | read |
| `azure_metricas` | Métricas de rendimiento/disponibilidad | No | read |

Solo lectura: ninguna tool de actuación sobre recursos (crear, parar, escalar) se contempla en la propuesta — la operativa es de los equipos técnicos.

## Notas relacionadas
- [[DW-02-finops-presupuesto]]
- [[DW-03-ops-control-sistemas]]
- [[SK-DESVIACIONES-PRESUPUESTO]]
- [[SK-CONTROL-SISTEMAS]]
- [[paquetes/aliseda-cio/paquete/03-mcp/MCP-JIRA|MCP-JIRA]]
