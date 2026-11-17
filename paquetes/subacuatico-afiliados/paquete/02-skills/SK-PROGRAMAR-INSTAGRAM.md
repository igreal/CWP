---
id: SK-PROGRAMAR-INSTAGRAM
tipo: skill
nombre: Programar en Instagram
categoria: Publicación
version: 2.0.0
estado: publicado
riesgo: alto
usada_por: [DW-06]
mcp_requeridos: [MCP-META]
mcp_opcionales: []
---

# SK-PROGRAMAR-INSTAGRAM · Programar en Instagram

## Descripción
Deja el reel (y carrusel si procede) en la cola de Instagram.

## Cuándo usarla
Tras la aprobación de HUM-04.

## Entradas
- short.mp4
- miniatura-short.jpg
- Pie de foto

## Procedimiento
1. ig_limite.
2. ig_programar(REELS, short.mp4, pie, fecha, portada).
3. ig_cola para confirmar el estado.

## Salidas
- Publicación en cola

## Validaciones y guardarraíles
- Patrocinio: pedir a HUM-04 la etiqueta de colaboración pagada en la app.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-META`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Alto: efecto público, legal o económico inmediato; requiere aprobación humana.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PROGRAMAR-INSTAGRAM|SK-PROGRAMAR-INSTAGRAM]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-BLOG|SK-PROGRAMAR-BLOG]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-TIKTOK|SK-PROGRAMAR-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-YOUTUBE|SK-PROGRAMAR-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-META|MCP-META]]
