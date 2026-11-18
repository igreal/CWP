---
id: SK-PROGRAMAR-TIKTOK
tipo: skill
nombre: Programar en TikTok
categoria: Publicación
version: 2.0.0
estado: publicado
riesgo: alto
usada_por: [DW-06]
mcp_requeridos: [MCP-TIKTOK]
mcp_opcionales: []
---

# SK-PROGRAMAR-TIKTOK · Programar en TikTok

## Descripción
Deja el short en la cola de TikTok con sus etiquetas de IA y marca.

## Cuándo usarla
Tras la aprobación de HUM-04.

## Entradas
- short.mp4
- Texto de TikTok

## Procedimiento
1. tt_cuenta.
2. tt_programar(pieza, texto, fecha, short.mp4, contenido_ia, contenido_marca).
3. tt_cola para confirmar.

## Salidas
- Publicación en cola

## Validaciones y guardarraíles
- Sin auditoría de la app solo se publica en privado.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-TIKTOK`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Alto: efecto público, legal o económico inmediato; requiere aprobación humana.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PROGRAMAR-TIKTOK|SK-PROGRAMAR-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-BLOG|SK-PROGRAMAR-BLOG]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-INSTAGRAM|SK-PROGRAMAR-INSTAGRAM]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-YOUTUBE|SK-PROGRAMAR-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
