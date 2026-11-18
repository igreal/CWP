---
id: SK-VERIFICAR-SEGURIDAD-BUCEO
tipo: skill
nombre: Verificar seguridad de buceo
categoria: Verificación
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-04]
mcp_requeridos: [MCP-RAG, MCP-DAM]
mcp_opcionales: []
---

# SK-VERIFICAR-SEGURIDAD-BUCEO · Verificar seguridad de buceo

## Descripción
Revisa textos, imágenes y vídeos con la lista de seguridad de KB-SEGURIDAD-ETICA.

## Cuándo usarla
Cuando un agente autorizado (DW-04) necesite: revisa textos, imágenes y vídeos con la lista de seguridad de KB-SEGURIDAD-ETICA.

## Entradas
- Pieza

## Procedimiento
1. Equipo completo y bien configurado (regulador en boca, octopus, manómetro/ordenador, chaleco, lastre, máscara, aletas).
2. Compañero cuando la escena lo requiere.
3. Flotabilidad y posición.
4. Profundidad coherente con el nivel descrito.
5. Señales correctas.
6. Procedimientos (descenso, ascenso, parada de seguridad) correctos.
7. Ausencia de conductas prohibidas.

## Salidas
- Informe de seguridad

## Validaciones y guardarraíles
- Contenido formativo ⇒ validación HUM-06 obligatoria.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RAG`
- `MCP-DAM`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-04-verificador-cientifico-seguridad]]
- [[SK-ILUSTRACION-CIENTIFICA-TECNICA]]
- [[SK-REVISION-PUBLICIDAD]]
- [[SK-VERIFICAR-ESPECIES]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[MCP-DAM]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
