---
id: SK-PARTE-PRODUCCION
tipo: skill
nombre: Parte diario de producción
categoria: Coordinación
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-00]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-META, MCP-TIKTOK]
---

# SK-PARTE-PRODUCCION · Parte diario de producción

## Descripción
Resume el estado del flujo de publicación, los riesgos de retraso y los atascos.

## Cuándo usarla
Cada mañana (08:45) y a petición.

## Entradas
- Backlog
- Colas de Instagram y TikTok
- KB-KPIS

## Procedimiento
1. Agrupar el Backlog por Estado y calcular días planificados e ideas en reserva.
2. Listar piezas que se publican en ≤ 72 h y no están Revisado.
3. Listar atascos (> 24 h sin cambio) con su responsable.
4. Revisar colas con error o retenidas.
5. Redactar el parte (Urgente · Riesgo · Atascos · Números) y enviarlo a HUM-02.

## Salidas
- Parte en Markdown en Mi inbox de HUM-02

## Validaciones y guardarraíles
- Solo datos del backlog y las colas; nada estimado sin decirlo.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-META`
- `MCP-TIKTOK`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-00-coordinador-redaccion|DW-00-coordinador-redaccion]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PARTE-PRODUCCION|SK-PARTE-PRODUCCION]]
- [[paquetes/fincas/paquete/02-skills/SK-PARTE-DIARIO|SK-PARTE-DIARIO]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-00-coordinador-redaccion|DW-00-coordinador-redaccion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-METRICAS-DIARIAS|SK-METRICAS-DIARIAS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
