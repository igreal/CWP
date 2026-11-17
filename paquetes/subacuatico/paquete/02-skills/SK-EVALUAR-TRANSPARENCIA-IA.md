---
id: SK-EVALUAR-TRANSPARENCIA-IA
tipo: skill
nombre: Evaluar transparencia IA
categoria: Cumplimiento
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-09]
mcp_requeridos: [MCP-CWP-CORE, MCP-RAG]
mcp_opcionales: []
---

# SK-EVALUAR-TRANSPARENCIA-IA · Evaluar transparencia IA

## Descripción
Decide qué marcado técnico y qué etiqueta visible necesita una pieza según el art. 50 del Reglamento de IA y la política interna.

## Cuándo usarla
Cuando un agente autorizado (DW-09) necesite: decide qué marcado técnico y qué etiqueta visible necesita una pieza según el art. 50 del Reglamento de IA y la política interna.

## Entradas
- Pieza con inventario de componentes y su origen

## Procedimiento
1. Identificar componentes sintéticos (texto, imagen, vídeo, audio, avatar).
2. ¿Fotorrealista o puede confundirse con real? ¿Representa persona o lugar real?
3. Texto de interés público: ¿revisión editorial humana documentada?
4. ¿Obra evidentemente artística/creativa? ⇒ etiquetado proporcionado.
5. Asignar etiqueta de TPL-01 y ubicación (pieza, pie, créditos, descripción, etiqueta nativa de plataforma).
6. Registrar decisión y fundamento.

## Salidas
- Decisión de etiquetado

## Validaciones y guardarraíles
- Ante la duda, etiquetar.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CWP-CORE`
- `MCP-RAG`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[SK-RETIRADA-CONTENIDO]]
- [[SK-REVISION-DERECHOS]]
- [[SK-REVISION-PUBLICIDAD]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
