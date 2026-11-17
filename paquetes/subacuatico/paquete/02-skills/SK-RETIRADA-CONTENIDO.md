---
id: SK-RETIRADA-CONTENIDO
tipo: skill
nombre: Retirada de contenido
categoria: Cumplimiento
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-09]
mcp_requeridos: [MCP-CMS, MCP-REDES, MCP-EMAIL, MCP-CWP-CORE]
mcp_opcionales: []
---

# SK-RETIRADA-CONTENIDO · Retirada de contenido

## Descripción
Gestiona reclamaciones y retiradas según [[SOP-07]].

## Cuándo usarla
Cuando un agente autorizado (DW-09) necesite: gestiona reclamaciones y retiradas según SOP-07.

## Entradas
- Reclamación

## Procedimiento
1. Registrar y acusar recibo.
2. Clasificar (derechos, imagen, error factual, datos personales, otros).
3. Evaluar urgencia; despublicar cautelarmente si E3.
4. Propuesta de resolución para HUM-05.
5. Ejecutar y comunicar.

## Salidas
- Expediente de retirada

## Validaciones y guardarraíles
- Plazos de respuesta < 48 h.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CMS`
- `MCP-REDES`
- `MCP-EMAIL`
- `MCP-CWP-CORE`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[SK-CAMPANA-PAGO]]
- [[SK-CONSENTIMIENTO-IMAGEN-VOZ]]
- [[SK-REVISION-DERECHOS]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[MCP-CMS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-EMAIL|MCP-EMAIL]]
- [[MCP-REDES]]
