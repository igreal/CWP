---
id: SK-INFORME-RENDIMIENTO
tipo: skill
nombre: Informe de rendimiento
categoria: Rendimiento
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-11, DW-14]
mcp_requeridos: [MCP-ANALITICA]
mcp_opcionales: [MCP-REDES, MCP-SEO, MCP-ADS]
---

# SK-INFORME-RENDIMIENTO · Informe de rendimiento

## Descripción
Elabora cuadros de mando e informes con conclusiones y recomendaciones.

## Cuándo usarla
Cuando un agente autorizado (DW-11, DW-14) necesite: elabora cuadros de mando e informes con conclusiones y recomendaciones.

## Entradas
- Periodo
- Ámbito (medio/cliente)

## Procedimiento
1. Extraer métricas.
2. Comparar con objetivo y periodo anterior.
3. Explicar causas.
4. Recomendar 3 acciones.

## Salidas
- Informe

## Validaciones y guardarraíles
- Solo datos reales; métricas agregadas sin datos personales.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-ANALITICA`

## MCP opcionales (si el agente los tiene)
- `MCP-REDES`
- `MCP-SEO`
- `MCP-ADS`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-11-rendimiento-paid-media]]
- [[DW-14-comercial-partnerships]]
- [[SK-CAMPANA-PAGO]]
- [[SK-MEDIA-KIT]]
- [[SK-PLAN-EDITORIAL]]
- [[paquetes/subacuatico/paquete/02-skills/SK-PROPUESTA-COMERCIAL|SK-PROPUESTA-COMERCIAL]]
- [[MCP-ADS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-REDES]]
- [[MCP-SEO]]
