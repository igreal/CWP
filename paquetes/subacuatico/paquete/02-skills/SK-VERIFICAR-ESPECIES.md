---
id: SK-VERIFICAR-ESPECIES
tipo: skill
nombre: Verificar especies (texto e imagen)
categoria: Verificación
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-04]
mcp_requeridos: [MCP-BIODIVERSIDAD, MCP-DAM]
mcp_opcionales: []
---

# SK-VERIFICAR-ESPECIES · Verificar especies (texto e imagen)

## Descripción
Comprueba identificación, anatomía, hábitat, profundidad y presencia real de especies en textos e imágenes.

## Cuándo usarla
Cuando un agente autorizado (DW-04) necesite: comprueba identificación, anatomía, hábitat, profundidad y presencia real de especies en textos e imágenes.

## Entradas
- Pieza
- Lugar y profundidad representados

## Procedimiento
1. Identificar especies representadas o citadas.
2. Validar nombre y rasgos diagnósticos (WoRMS, bibliografía).
3. Comprobar anatomía en la imagen (aletas, patrón, proporciones, número de brazos/tentáculos).
4. Comprobar presencia en la zona y profundidad (GBIF/OBIS, base propia).
5. Comprobar coherencia ecológica de la escena (especies que no coexisten, hábitat incorrecto).

## Salidas
- Informe por especie

## Validaciones y guardarraíles
- Ante duda en ilustración científica ⇒ HUM-06.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-BIODIVERSIDAD`
- `MCP-DAM`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-04-verificador-cientifico-seguridad]]
- [[SK-ILUSTRACION-CIENTIFICA-TECNICA]]
- [[SK-REVISION-PUBLICIDAD]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-SEGURIDAD-BUCEO|SK-VERIFICAR-SEGURIDAD-BUCEO]]
- [[MCP-BIODIVERSIDAD]]
- [[MCP-DAM]]
