---
id: SK-ENLACES-AFILIADO
tipo: skill
nombre: Generar enlaces de afiliado y redirecciones
categoria: Afiliación
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-08]
mcp_requeridos: [MCP-AFILIADOS, MCP-WORDPRESS]
mcp_opcionales: []
---

# SK-ENLACES-AFILIADO · Generar enlaces de afiliado y redirecciones

## Descripción
Crea enlaces con seguimiento <pieza>-<canal> y su /ir/ en WordPress.

## Cuándo usarla
Al preparar una ficha o sustituir un enlace roto.

## Entradas
- Programa, URL de producto, pieza, canal

## Procedimiento
1. af_generar_enlace(programa, pieza, canal, url).
2. Si hay ruta_redireccion: wp_crear_redireccion(origen, destino=url_afiliado).
3. Anotar el enlace a usar en el texto y los atributos rel="sponsored noopener".

## Salidas
- Enlaces listos

## Validaciones y guardarraíles
- Amazon sin /ir/; solo dominios del programa.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-AFILIADOS`
- `MCP-WORDPRESS`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-ENLACES-AFILIADO|SK-ENLACES-AFILIADO]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-08-gestor-afiliacion|DW-08-gestor-afiliacion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-FICHA-AFILIACION|SK-FICHA-AFILIACION]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-INGRESOS-AFILIACION|SK-INGRESOS-AFILIACION]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REVISION-CALIDAD|SK-REVISION-CALIDAD]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
