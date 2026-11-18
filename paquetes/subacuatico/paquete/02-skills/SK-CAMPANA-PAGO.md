---
id: SK-CAMPANA-PAGO
tipo: skill
nombre: Campaña de pago
categoria: Rendimiento
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-11]
mcp_requeridos: [MCP-ADS, MCP-CWP-CORE]
mcp_opcionales: []
---

# SK-CAMPANA-PAGO · Campaña de pago

## Descripción
Diseña, lanza (con token) y optimiza campañas publicitarias.

## Cuándo usarla
Cuando un agente autorizado (DW-11) necesite: diseña, lanza (con token) y optimiza campañas publicitarias.

## Entradas
- Objetivo
- Presupuesto aprobado
- Creatividades aprobadas

## Procedimiento
1. Estructura y públicos.
2. Borrador en plataforma.
3. Solicitar aprobación.
4. Activar con token.
5. Optimizar dentro de límites; informar.

## Salidas
- Campaña activa + informe

## Validaciones y guardarraíles
- Nunca superar presupuesto aprobado.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-ADS`
- `MCP-CWP-CORE`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-11-rendimiento-paid-media]]
- [[SK-CONSENTIMIENTO-IMAGEN-VOZ]]
- [[SK-RETIRADA-CONTENIDO]]
- [[SK-REVISION-DERECHOS]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[MCP-ADS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
