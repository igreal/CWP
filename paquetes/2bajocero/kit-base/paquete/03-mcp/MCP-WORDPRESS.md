---
id: MCP-WORDPRESS
tipo: mcp
nombre: WordPress del departamento
version: 2.0.0
estado: activo
origen: "Propio (mcp-servers)"
endpoint: http://mcp-wordpress:8120/sse
requiere_aprobacion: no
---

# MCP-WORDPRESS · WordPress del departamento

## Propósito
Blog del departamento: borradores de artículos, biblioteca de medios, programación de publicaciones, enlaces cortos de afiliado /ir/ y comentarios.

## Origen e implementación
- **Implementación**: Servidor propio `mcp-servers/servers/wordpress_server.py` sobre la API REST de WordPress con contraseña de aplicación (`WP_URL`, `WP_USER`, `WP_APP_PASSWORD`). Enlaces cortos con el plugin Redirection. Guarda `articulo.html` en la carpeta de la pieza.
- **Endpoint en CWP**: `http://mcp-wordpress:8120/sse` (servicio `mcp-wordpress` del docker-compose).

## Tools

| Tool | Descripción | Aprobación humana previa | Gobierno |
|---|---|---|---|
| `wp_estado` | Sitio, usuario conectado, modo de publicación (privado/público) y si el plugin Redirection está disponible | No | read |
| `wp_buscar_entradas` | Entradas del blog | No | read |
| `wp_leer_entrada` | Una entrada con su HTML (raw) y metadatos | No | read |
| `wp_mesa_editorial` | Mesa editorial: entradas por estado, con pantalla `ui://wordpress/mesa-editorial` | No | read |
| `wp_taxonomias` | Categorías y etiquetas más usadas del blog | No | read |
| `wp_comentarios` | Comentarios del blog (estado: approve, hold, spam) | No | read |
| `wp_sincronizar_blog` | Descarga todas las entradas con su estado a la copia local (`blog/entradas/<id>.json` + `blog/indice.json`) y quita lo que ya no exista | No | write |
| `wp_copia_local` | Consulta la copia local del blog sin llamar a WordPress (índice por estado o una entrada con su HTML) | No | read |
| `wp_crear_borrador` | Crea el artículo en BORRADOR (nunca publica) y guarda articulo.html en la carpeta de la pieza | No | external |
| `wp_actualizar_entrada` | Actualiza una entrada | Sí | external |
| `wp_subir_medio` | Sube a la biblioteca de medios un fichero de la carpeta de la pieza (portada.jpg, central.jpg…) | No | external |
| `wp_insertar_imagen` | Sustituye en un borrador el marcador (por defecto <!-- IMAGEN_CENTRAL -->) por la imagen ya subida con wp_subir_medio (figure + img con alt + figcaption con el crédito o «Imagen generada con IA») | No | external |
| `wp_programar` | Programa la publicación de una entrada en fecha_hora (ISO 8601, hora de Madrid si no lleva zona) | Sí | external |
| `wp_crear_redireccion` | Enlace corto de afiliado /ir/<slug> → URL de afiliado (plugin Redirection, 307, sin indexar) | No | external |
| `wp_responder_comentario` | Responde a un comentario del blog como la cuenta autorizada del departamento (aprobado por una persona) | Sí | external |
| `wp_sincronizar_historico` | Descarga a la BD de contenidos del departamento todas las entradas (cualquier estado) y comentarios, casadas con las piezas; incremental por defecto; en segundo plano. Solo el departamento de `WP_DEPARTAMENTO` | No | write |
| `wp_trabajo` | Estado de un trabajo en segundo plano del blog | No | read |

`read` = lectura · `write` = produce ficheros o registros internos del departamento · `external` = efecto fuera de CWP (se concede tool a tool; en modo prueba va en seco). «Aprobación humana previa»: el agente solo la usa dentro de un ciclo con la aprobación de su supervisor registrada.

## Agentes autorizados
Los permisos concretos de cada agente (qué tools) están en su ficha, sección *MCP y permisos*.

## Seguridad
- Los artículos se crean siempre en borrador; publicar solo con `wp_programar` y en modo público.
- Una entrada ya publicada solo se modifica con `permitir_publicada=true` (corrección aprobada).
- Sin borrado de entradas ni de medios.
- Avisos automáticos de calidad: sin <h1>, con <h2>, `rel="sponsored"` en enlaces de afiliado, `alt` en imágenes, longitud mínima.
- Toda llamada queda en la auditoría de CWP con agente, ciclo, parámetros y resultado.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-META|MCP-META]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-TIKTOK|MCP-TIKTOK]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-YOUTUBE|MCP-YOUTUBE]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
