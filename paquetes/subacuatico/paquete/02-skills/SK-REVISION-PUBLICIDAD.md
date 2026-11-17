---
id: SK-REVISION-PUBLICIDAD
tipo: skill
nombre: Revisión publicitaria
categoria: Cumplimiento
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-09]
mcp_requeridos: [MCP-RAG]
mcp_opcionales: []
---

# SK-REVISION-PUBLICIDAD · Revisión publicitaria

## Descripción
Comprueba identificación de contenido comercial y ausencia de publicidad engañosa.

## Cuándo usarla
Cuando un agente autorizado (DW-09) necesite: comprueba identificación de contenido comercial y ausencia de publicidad engañosa.

## Entradas
- Pieza

## Procedimiento
1. ¿Hay contraprestación, afiliación o producto cedido? ⇒ identificación clara.
2. Afirmaciones sobre destinos, centros o productos: comprobables.
3. Imágenes que exageren (visibilidad, fauna, instalaciones) ⇒ corregir o etiquetar como ilustrativas.
4. Herramientas de contenido de marca de cada plataforma activadas.

## Salidas
- Informe publicitario

## Validaciones y guardarraíles
- Imágenes promocionales de un lugar real no pueden mostrar lo que el lugar no ofrece.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RAG`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[SK-RETIRADA-CONTENIDO]]
- [[SK-REVISION-DERECHOS]]
- [[SK-VERIFICAR-ESPECIES]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
