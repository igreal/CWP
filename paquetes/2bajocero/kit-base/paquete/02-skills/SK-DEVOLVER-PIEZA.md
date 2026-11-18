---
id: SK-DEVOLVER-PIEZA
tipo: skill
nombre: Devolver o aprobar una pieza
categoria: Calidad
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-CONTENIDOS, MCP-MEDIA]
mcp_opcionales: []
---

# SK-DEVOLVER-PIEZA · Devolver o aprobar una pieza

## Descripción
Cierra la revisión: Devuelto con instrucciones o Revisado al canal de publicación.

## Cuándo usarla
Al terminar la revisión.

## Entradas
- revision.md

## Procedimiento
1. Si hay KO y datos.devoluciones ≥ 2 (tope): no se devuelve a los agentes; pieza_registrar_qa(ok=false) y responsable HUM-03 y notificar_usuario(tipo="accion") con el resumen y una propuesta. CWP retiene además cualquier tercera devolución de la misma pieza.
2. Si hay KO y datos.devoluciones < 2: pieza_registrar_qa(ok=false, motivo) (Devuelto; suma la devolución) y un mensaje por destinatario (asunto «<código> · Devuelto · título»): textos y locución/duración → DW-03; imagen y montaje → DW-04; enlaces rotos, productos y programas → DW-08.
3. Si todo OK: Estado Revisado y mensaje al canal publicacion.

## Salidas
- Pieza actualizada en el backlog y mensaje

## Validaciones y guardarraíles
- Nunca aprobar con puntos pendientes salvo los visuales señalados a la persona que aprueba.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTENIDOS`
- `MCP-MEDIA`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-REVISION-CALIDAD|SK-REVISION-CALIDAD]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-DEVOLVER-PIEZA|SK-DEVOLVER-PIEZA]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-07-revision|SOP-07-revision]]
