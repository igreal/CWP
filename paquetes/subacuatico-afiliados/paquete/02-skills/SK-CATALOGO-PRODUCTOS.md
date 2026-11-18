---
id: SK-CATALOGO-PRODUCTOS
tipo: skill
nombre: Mantener el catálogo de productos y destinos
categoria: Afiliación
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-08]
mcp_requeridos: [MCP-AFILIADOS, MCP-INVESTIGACION]
mcp_opcionales: []
---

# SK-CATALOGO-PRODUCTOS · Mantener el catálogo de productos y destinos

## Descripción
Documenta productos y destinos afiliables con especificaciones verificadas.

## Cuándo usarla
Cuando una pieza necesita productos nuevos o en la revisión mensual.

## Entradas
- Fichas oficiales

## Procedimiento
1. inv_leer_web de la ficha oficial.
2. af_alta_producto con URL limpia, categoría, nivel y notas con fuente.
3. Retirar del uso productos descatalogados (nota en el catálogo).

## Salidas
- Catálogo actualizado

## Validaciones y guardarraíles
- Nada de opiniones inventadas; solo especificaciones y para quién es.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-AFILIADOS`
- `MCP-INVESTIGACION`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-CATALOGO-PRODUCTOS|SK-CATALOGO-PRODUCTOS]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-08-gestor-afiliacion|DW-08-gestor-afiliacion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-FICHA-AFILIACION|SK-FICHA-AFILIACION]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-INGRESOS-AFILIACION|SK-INGRESOS-AFILIACION]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-SALUD-ENLACES|SK-SALUD-ENLACES]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
