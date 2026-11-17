---
id: SK-MINIATURAS
tipo: skill
nombre: Miniaturas de YouTube y Shorts
categoria: Producción visual
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-04]
mcp_requeridos: [MCP-MEDIA]
mcp_opcionales: []
---

# SK-MINIATURAS · Miniaturas de YouTube y Shorts

## Descripción
Compone las miniaturas a partir de la portada.

## Cuándo usarla
Tras la portada.

## Entradas
- portada-base
- Título de 3-6 palabras

## Procedimiento
1. media_componer_imagen formato youtube con título y etiqueta opcional.
2. media_componer_imagen formato short.
3. media_info para comprobar tamaño (< 2 MB) y dimensiones.

## Salidas
- miniatura-youtube.jpg, miniatura-short.jpg

## Validaciones y guardarraíles
- Sin clickbait que el vídeo no cumpla ni logotipos de marcas.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-MEDIA`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-MINIATURAS|SK-MINIATURAS]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-04-disenador-video|DW-04-disenador-video]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-IMAGENES-PIEZA|SK-IMAGENES-PIEZA]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-SHORT-VERTICAL|SK-SHORT-VERTICAL]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-VIDEO-YOUTUBE|SK-VIDEO-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
