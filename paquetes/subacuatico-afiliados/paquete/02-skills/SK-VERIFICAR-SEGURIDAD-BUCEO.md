---
id: SK-VERIFICAR-SEGURIDAD-BUCEO
tipo: skill
nombre: Verificar la seguridad del buceo
categoria: Calidad
version: 2.0.0
estado: publicado
riesgo: alto
usada_por: [DW-11]
mcp_requeridos: [MCP-INVESTIGACION]
mcp_opcionales: [MCP-MEDIA]
---

# SK-VERIFICAR-SEGURIDAD-BUCEO · Verificar la seguridad del buceo

## Descripción
Comprueba que textos, guiones e imágenes no muestran ni recomiendan prácticas inseguras.

## Cuándo usarla
Tipos seguridad, tecnica, guia_destino, crucero y cualquier duda.

## Entradas
- KB-SEGURIDAD-ETICA
- ia.json
- guion.md

## Procedimiento
1. Contrastar cada recomendación con KB-SEGURIDAD-ETICA y fuentes (DAN, certificadoras).
2. Revisar prompts de imagen y escenas.
3. Veto si hay riesgo; consulta a HUM-07 si hace falta criterio experto.

## Salidas
- Veredicto de seguridad en verificacion.md

## Validaciones y guardarraíles
- Ante la duda, matizar o vetar.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-INVESTIGACION`

## MCP opcionales (si el agente los tiene)
- `MCP-MEDIA`

## Nivel de riesgo
Alto: efecto público, legal o económico inmediato; requiere aprobación humana.

## Notas relacionadas
- [[SK-VERIFICAR-SEGURIDAD-CONTENIDO]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-11-verificador-seguridad|DW-11-verificador-seguridad]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REVISION-CUMPLIMIENTO|SK-REVISION-CUMPLIMIENTO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-SEGURIDAD-BUCEO|SK-VERIFICAR-SEGURIDAD-BUCEO]]
