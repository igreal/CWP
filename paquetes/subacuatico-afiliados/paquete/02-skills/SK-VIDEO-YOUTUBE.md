---
id: SK-VIDEO-YOUTUBE
tipo: skill
nombre: Vídeo de YouTube de ~3 minutos
categoria: Producción visual
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-04]
mcp_requeridos: [MCP-MEDIA]
mcp_opcionales: []
---

# SK-VIDEO-YOUTUBE · Vídeo de YouTube de ~3 minutos

## Descripción
Monta el vídeo resumen con texto sobreimpreso, locución y música.

## Cuándo usarla
Tras las imágenes y la locución.

## Entradas
- escenas-youtube.json
- locucion-youtube.txt

## Procedimiento
1. media_locucion → locucion-youtube.wav.
2. Completar escenas con visuales (imágenes, clips de Veo o Pexels).
3. media_montar_video formato youtube con locución y música.
4. media_trabajo hasta terminado; media_info: 160-200 s.

## Salidas
- video-youtube.mp4

## Validaciones y guardarraíles
- Rótulo de IA si hay material sintético realista.
- Música solo de musica/.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-MEDIA`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-VIDEO-YOUTUBE|SK-VIDEO-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-04-disenador-video|DW-04-disenador-video]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-GUION-VIDEO|SK-GUION-VIDEO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-IMAGENES-PIEZA|SK-IMAGENES-PIEZA]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-SHORT-VERTICAL|SK-SHORT-VERTICAL]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
