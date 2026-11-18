---
id: SK-RETIRAR-CORREGIR
tipo: skill
nombre: Retirar o corregir contenido publicado
categoria: Publicación
version: 2.0.0
estado: publicado
riesgo: alto
usada_por: [DW-06]
mcp_requeridos: [MCP-WORDPRESS]
mcp_opcionales: [MCP-YOUTUBE, MCP-META, MCP-TIKTOK]
---

# SK-RETIRAR-CORREGIR · Retirar o corregir contenido publicado

## Descripción
Aplica una corrección o retirada aprobada (SOP-10).

## Cuándo usarla
Solo con aprobación de HUM-03 y HUM-01.

## Entradas
- Decisión aprobada
- Pieza afectada

## Procedimiento
1. Cancelar lo pendiente en colas (ig_cancelar, tt_cancelar).
2. WordPress: corrección con nota de fe de errores o paso a borrador (wp_actualizar_entrada permitir_publicada).
3. YouTube: yt_actualizar_video o pedir a HUM-04 la retirada manual.
4. Registrar en la pieza (pieza_actualizar / pieza_registrar_proveniencia) y en revision.md.

## Salidas
- Corrección aplicada y registrada

## Validaciones y guardarraíles
- Las tools no borran: la eliminación definitiva la hace una persona.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-WORDPRESS`

## MCP opcionales (si el agente los tiene)
- `MCP-YOUTUBE`
- `MCP-META`
- `MCP-TIKTOK`

## Nivel de riesgo
Alto: efecto público, legal o económico inmediato; requiere aprobación humana.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PROGRAMAR-BLOG|SK-PROGRAMAR-BLOG]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-TIKTOK|SK-PROGRAMAR-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-RETIRAR-CORREGIR|SK-RETIRAR-CORREGIR]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-10-retirada-correccion|SOP-10-retirada-correccion]]
