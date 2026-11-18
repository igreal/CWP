---
id: SK-PROGRAMAR-BLOG
tipo: skill
nombre: Programar el artículo en WordPress
categoria: Publicación
version: 2.0.0
estado: publicado
riesgo: alto
usada_por: [DW-06]
mcp_requeridos: [MCP-WORDPRESS]
mcp_opcionales: []
---

# SK-PROGRAMAR-BLOG · Programar el artículo en WordPress

## Descripción
Programa la entrada en su fecha y hora.

## Cuándo usarla
Tras la aprobación de HUM-04.

## Entradas
- ID WordPress
- Fecha y hora

## Procedimiento
1. wp_estado (modo de publicación).
2. wp_programar(id, pieza, fecha_hora).
3. Actualizar emisiones (registro_guardar(tipo="emision")) y la pieza (pieza_actualizar, pieza_cambiar_estado).

## Salidas
- Entrada programada (o borrador en modo privado)

## Validaciones y guardarraíles
- Solo con aprobación humana explícita.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-WORDPRESS`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Alto: efecto público, legal o económico inmediato; requiere aprobación humana.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-RETIRAR-CORREGIR|SK-RETIRAR-CORREGIR]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-BLOG|SK-PROGRAMAR-BLOG]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-INSTAGRAM|SK-PROGRAMAR-INSTAGRAM]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-TIKTOK|SK-PROGRAMAR-TIKTOK]]
