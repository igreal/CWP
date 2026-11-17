---
id: MCP-MEDIA
tipo: mcp
nombre: Estudio de medios y carpeta de piezas
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-media:8126/sse
requiere_aprobacion: no
---

# MCP-MEDIA · Estudio de medios y carpeta de piezas

## Propósito
Carpeta de cada pieza y producción visual: generación con IA (imagen, clips de Veo, voz), banco de imágenes reales (Pexels), portadas y miniaturas, y montaje del vídeo de YouTube y del short.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/media_server.py` (imagen `Dockerfile.media` con ffmpeg). Gemini con `GEMINI_API_KEY`; Pexels con `PEXELS_API_KEY`. Los trabajos largos corren en segundo plano (`media_trabajo`).
- **Endpoint en CWP**: `http://mcp-media:8126/sse` (servicio `mcp-media` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `pieza_listar` | Ficheros de la carpeta de la pieza (tamaño, duración de vídeos/audios) y sus metadatos (WordPress, publicaciones, afiliación, IA) | No | read |
| `pieza_guardar_texto` | Guarda un texto en la carpeta de la pieza: guion.md, escenas-youtube.json, escenas-short.json, textos-redes.md, ficha-afiliacion.md, revision.md, locucion-youtube.txt… (no articulo.html: lo escribe wp_crear_borrador) | No | write |
| `pieza_leer_texto` | Lee un texto de la carpeta de la pieza (articulo.html, guion.md, revision.md, metadatos.json…) | No | read |
| `media_info` | Dimensiones, duración, códecs y tamaño de una imagen, audio o vídeo de la pieza | No | read |
| `media_trabajo` | Estado de un trabajo largo (clip de Veo, locución, montaje) | No | read |
| `media_generar_imagen` | Genera una imagen con IA y la guarda como <nombre> (.png o .jpg) en la carpeta de la pieza | No | write |
| `media_generar_clip` | Genera un clip de vídeo con Veo (4, 6 u 8 s; 16:9 o 9:16) y lo guarda como <nombre>.mp4 | No | write |
| `media_locucion` | Locución sintética (WAV) del texto | No | write |
| `media_buscar_stock` | Busca fotos o vídeos REALES con licencia libre en Pexels (consulta en inglés: «manta ray», «coral reef red sea», «scuba diver descending») | No | read |
| `media_descargar_stock` | Descarga a la pieza una foto o vídeo de Pexels (url_descarga de media_buscar_stock) y anota el crédito (autor y URL) en creditos.json para citarlo en el artículo y la descripción | No | write |
| `media_componer_imagen` | Compone una imagen final a partir de una base de la pieza: formato youtube (miniatura 1280×720), short (portada 1080×1920), blog (destacada 1200×675), central (1600×900), instagram (1080×1350) o cuadrado | No | write |
| `media_montar_video` | Monta un vídeo | No | write |

`read` = lectura · `write` = produce ficheros o registros internos de Subacuático · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Solo escribe dentro de `datos/subacuatico/piezas/<ID>/`; los nombres de fichero se validan.
- Toda generación con IA se registra en `ia.json` y marca la pieza como contenido con IA.
- Los prompts visuales llevan reglas de buceo responsable (flotabilidad, no tocar fauna, equipo completo) y sin marcas ni textos.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
