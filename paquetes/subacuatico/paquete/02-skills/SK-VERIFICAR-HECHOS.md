---
id: SK-VERIFICAR-HECHOS
tipo: skill
nombre: Verificar hechos
categoria: Verificación
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-04]
mcp_requeridos: [MCP-WEB, MCP-RAG]
mcp_opcionales: []
---

# SK-VERIFICAR-HECHOS · Verificar hechos

## Descripción
Contrasta cada afirmación factual de una pieza con su fuente.

## Cuándo usarla
Cuando un agente autorizado (DW-04) necesite: contrasta cada afirmación factual de una pieza con su fuente.

## Entradas
- Pieza con mapa de afirmaciones
- Dossier

## Procedimiento
1. Extraer afirmaciones verificables.
2. Contrastar con fuente; buscar fuente adicional si es débil.
3. Clasificar: verificada / corregir / eliminar / consultar experto.

## Salidas
- Informe de verificación

## Validaciones y guardarraíles
- Sin fuente no hay afirmación.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-WEB`
- `MCP-RAG`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-04-verificador-cientifico-seguridad]]
- [[SK-REVISION-DERECHOS]]
- [[SK-REVISION-PUBLICIDAD]]
- [[SK-VERIFICAR-ESPECIES]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-SEGURIDAD-BUCEO|SK-VERIFICAR-SEGURIDAD-BUCEO]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
- [[MCP-WEB]]
