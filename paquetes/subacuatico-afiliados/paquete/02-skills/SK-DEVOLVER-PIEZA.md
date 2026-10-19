---
id: SK-DEVOLVER-PIEZA
tipo: skill
nombre: Devolver o aprobar una pieza
categoria: Calidad
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-SHEETS, MCP-MEDIA]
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
1. Si hay KO y Nº devoluciones ≥ 2 (tope): no se devuelve a los agentes; Responsable actual HUM-03 y notificar_usuario(tipo="accion") con el resumen y una propuesta. Kiril retiene además cualquier tercera devolución de la misma pieza.
2. Si hay KO y Nº devoluciones < 2: Estado Devuelto, Nº devoluciones +1 y un mensaje por destinatario (asunto «SUB-… · Devuelto · título»): textos y locución/duración → DW-03; imagen y montaje → DW-04; enlaces rotos, productos y programas → DW-08.
3. Si todo OK: Estado Revisado y mensaje al canal publicacion.

## Salidas
- Backlog actualizado y mensaje

## Validaciones y guardarraíles
- Nunca aprobar con puntos pendientes salvo los visuales señalados a la persona que aprueba.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`
- `MCP-MEDIA`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.
