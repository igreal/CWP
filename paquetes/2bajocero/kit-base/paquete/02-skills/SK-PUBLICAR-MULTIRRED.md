---
id: SK-PUBLICAR-MULTIRRED
tipo: skill
nombre: Publicar en todas las redes a la vez
categoria: Publicación
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-06]
mcp_requeridos: []
mcp_opcionales: [MCP-META, MCP-TIKTOK, MCP-YOUTUBE, MCP-WORDPRESS, MCP-X, MCP-LINKEDIN, MCP-PINTEREST]
---

# SK-PUBLICAR-MULTIRRED · Publicar en todas las redes a la vez

Adaptada de `post-everywhere` (postoncehq/postonce-skills, MIT) al modelo CWP:
una idea → un post nativo por red → aprobación humana → publicación por los MCP
concedidos (las redes sin MCP quedan listas para pegar).

## Descripción
Convierte una idea, borrador, artículo o pieza aprobada en un paquete de posts
nativos — uno por cada red — y los publica o programa donde haya MCP. Misma
idea, distinta forma: cada red lleva su propia primera línea, su largo y su
formato. Nunca el mismo texto pegado en todas partes.

## Cuándo usarla
Cuando se pide «publica esto en todas las redes», «adapta esta pieza a redes»,
«crosspost», o preparar el paquete de difusión de una pieza ya aprobada.

## Entradas
- Fuente: texto, enlace, transcripción o pieza del backlog (con su carpeta).
- Redes destino: si no se indican, proponer todas las activas y dejar que el
  humano quite las que no quiera.
- Media disponible por red (foto, carrusel, vídeo, short).

## Procedimiento
1. **Destinos.** Lista las redes con MCP concedido (Meta, TikTok, YouTube, X, LinkedIn, Pinterest,
   blog) más las de solo-copy (Threads, Bluesky). Si el
   humano dijo «todas», propón todas y confirma.
2. **La idea.** Extrae UN solo punto — el más útil o sorprendente. Cifras,
   fechas y citas tal cual la fuente; nada se inventa.
3. **Versión nativa por red** (tabla más abajo). Cuenta los caracteres de cada
   versión antes de darla por buena: las redes cortan sin avisar.
4. **Media por destino.** Casa cada media con su red. Las que exigen media sin
   tenerla (Instagram, TikTok, Pinterest) se apartan y se avisa — o se pide la
   imagen/vídeo que falta.
5. **Paquete en artefacto.** Crea un artefacto markdown «Pack social — <pieza>»
   con una sección por red: texto final, hashtags, media asociada y hora
   propuesta. El humano lo revisa y lo edita en el lienzo.
6. **Confirmación única.** Resume en tabla: red, cuenta, texto exacto, media,
   hora. Con el sí, publica o programa cada red por su MCP (las escrituras piden
   confirmación de por sí). Las redes sin MCP quedan marcadas «listo para
   pegar».
7. **Informe por red.** Una línea por destino: publicado con URL, programado,
   en cola, o fallido con el error. Reintenta solo el destino fallido, nunca el
   paquete entero.

## Matriz por red
| Red | Límite | Qué funciona |
|---|---|---|
| LinkedIn | 3.000 | Las 2 primeras líneas deciden el «ver más». Frases cortas, postura, una pregunta al final. Enlace en el cuerpo o en primer comentario. |
| X | 280 | Una línea afilada. Cifras y concreción. Hasta 4 imágenes, 1 GIF o 1 vídeo. |
| Threads | 500 | Conversacional, algo más suelto que X. Carrusel de hasta 10 medios. |
| Bluesky | 300 | Claro y directo. Enlaces, #etiquetas y @menciones como texto enriquecido. |
| Facebook | 63.206 | Cercano, primera persona del plural, llamada a la acción clara. Hasta 10 fotos; vídeo como Reel. |
| Instagram | 2.200 | Media obligatoria. Gancho en la línea 1, valor, 3-5 hashtags concretos. Carrusel 2-10 o Reel. |
| TikTok | 2.200 | Media obligatoria (vídeo o slideshow). Caption estilo búsqueda con las palabras que la gente teclea; hasta 5 hashtags. |
| YouTube | título 100, desc. 5.000 | Vídeo obligatorio. Título con keyword; vídeo vertical <3 min = Short. |
| Pinterest | título 100, desc. 500 | Imagen o vídeo. Título y descripción con keywords; enlace a la fuente. |
| Blog (WP) | — | Versión larga o nota derivada con enlace canonical a la pieza original. |

## Salidas
- Artefacto «Pack social» con las versiones por red (editable por el humano).
- Publicaciones programadas/publicadas por MCP + informe por red.
- Copys listos para pegar en las redes sin conector.

## done_when
Cada red confirmada tiene su post publicado, programado o marcado «listo para
pegar» con su copy final en el artefacto, y el informe por red está escrito en
la conversación.

## Validaciones y guardarraíles
- Una idea por post; un post no es un resumen de la pieza entera.
- Publicar o programar es efecto público: siempre tras revisión humana del pack
  y confirmación explícita (HUM-04 u otra aprobación del proceso vigente).
- Nada se inventa: todo dato procede de la fuente, del backlog o de una fuente
  citada. Patrocinio y claims comerciales siguen las líneas rojas vigentes.
- Si una red exige media que no hay, se aparta y se dice — no se publica texto
  donde la red lo prohíbe.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## Nivel de riesgo
Alto: efecto público inmediato en varias redes a la vez; requiere aprobación humana.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PROGRAMAR-INSTAGRAM|SK-PROGRAMAR-INSTAGRAM]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-TEXTOS-REDES|SK-TEXTOS-REDES]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PLANIFICAR-EMISIONES|SK-PLANIFICAR-EMISIONES]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
