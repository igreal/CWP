---
id: SK-PROGRAMAR-YOUTUBE
tipo: skill
nombre: Subir y programar en YouTube
categoria: Publicación
version: 2.0.0
estado: publicado
riesgo: alto
usada_por: [DW-06]
mcp_requeridos: [MCP-YOUTUBE]
mcp_opcionales: []
---

# SK-PROGRAMAR-YOUTUBE · Subir y programar en YouTube

## Descripción
Sube el vídeo y el short con metadatos, miniatura, declaraciones y comentario con enlaces.

## Cuándo usarla
Tras la aprobación de HUM-04.

## Entradas
- video-youtube.mp4
- short.mp4
- textos-redes.md

## Procedimiento
1. yt_subir_video del vídeo (publicar_en, miniatura, contenido_sintetico, promocion_pagada).
2. yt_trabajo hasta terminado.
3. Lo mismo con el short (es_short=true).
4. yt_comentar con enlaces y divulgación; pedir a HUM-04 que lo fije.

## Salidas
- IDs de vídeo y short

## Validaciones y guardarraíles
- Divulgación en las primeras líneas de la descripción.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-YOUTUBE`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Alto: efecto público, legal o económico inmediato; requiere aprobación humana.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PROGRAMAR-YOUTUBE|SK-PROGRAMAR-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-BLOG|SK-PROGRAMAR-BLOG]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-INSTAGRAM|SK-PROGRAMAR-INSTAGRAM]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-TIKTOK|SK-PROGRAMAR-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
