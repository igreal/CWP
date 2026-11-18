---
id: SK-VERIFICAR-HECHOS
tipo: skill
nombre: Verificar hechos, especies y datos
categoria: Calidad
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-11]
mcp_requeridos: [MCP-INVESTIGACION]
mcp_opcionales: [MCP-MEDIA]
---

# SK-VERIFICAR-HECHOS · Verificar hechos, especies y datos

## Descripción
Verifica afirmaciones de especies, destinos, cifras y equipo con fuentes primarias.

## Cuándo usarla
A petición de DW-03/DW-05 y en los tipos que lo exigen.

## Entradas
- Afirmaciones a verificar

## Procedimiento
1. inv_especie con el país del destino.
2. inv_leer_web de fuentes primarias.
3. Tabla de veredictos en verificacion.md.
4. Respuesta al agente que preguntó.

## Salidas
- verificacion.md

## Validaciones y guardarraíles
- Wikipedia nunca como única fuente.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-INVESTIGACION`

## MCP opcionales (si el agente los tiene)
- `MCP-MEDIA`

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[SK-VERIFICAR-SEGURIDAD-CONTENIDO]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-11-verificador-seguridad|DW-11-verificador-seguridad]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-VERIFICAR-SEGURIDAD-BUCEO|SK-VERIFICAR-SEGURIDAD-BUCEO]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-INVESTIGACION|MCP-INVESTIGACION]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
