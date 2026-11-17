---
id: SK-INGRESOS-AFILIACION
tipo: skill
nombre: Importar y atribuir ingresos
categoria: Afiliación
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-08]
mcp_requeridos: [MCP-AFILIADOS]
mcp_opcionales: []
---

# SK-INGRESOS-AFILIACION · Importar y atribuir ingresos

## Descripción
Importa los informes de las redes y atribuye comisiones a pieza y canal.

## Cuándo usarla
Mensual (día 4) o cuando HUM-05 deja un informe nuevo.

## Entradas
- CSV en afiliados/informes/

## Procedimiento
1. af_importar_ingresos por fichero y programa.
2. af_informe agrupado por pieza, canal y programa.
3. Resumen a DW-07 y HUM-05 con lo no atribuido.

## Salidas
- Ingresos atribuidos y resumen

## Validaciones y guardarraíles
- Importación idempotente: no duplicar.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-AFILIADOS`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INGRESOS-AFILIACION|SK-INGRESOS-AFILIACION]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-08-gestor-afiliacion|DW-08-gestor-afiliacion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-CATALOGO-PRODUCTOS|SK-CATALOGO-PRODUCTOS]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-ENLACES-AFILIADO|SK-ENLACES-AFILIADO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-SALUD-ENLACES|SK-SALUD-ENLACES]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
