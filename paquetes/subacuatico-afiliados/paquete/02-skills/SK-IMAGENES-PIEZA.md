---
id: SK-IMAGENES-PIEZA
tipo: skill
nombre: Portada e imagen central
categoria: Producción visual
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-04]
mcp_requeridos: [MCP-MEDIA]
mcp_opcionales: [MCP-WORDPRESS]
---

# SK-IMAGENES-PIEZA · Portada e imagen central

## Descripción
Consigue o genera las imágenes base y compone portada e imagen central, y las sube a WordPress.

## Cuándo usarla
Tras el texto listo.

## Entradas
- KB-GUIA-VISUAL

## Procedimiento
1. Decidir real (Pexels) o sintética según el tema.
2. media_buscar_stock + media_descargar_stock o media_generar_imagen.
3. media_componer_imagen → portada.jpg (blog) y central.jpg (central).
4. wp_subir_medio, imagen destacada y wp_insertar_imagen en el marcador.

## Salidas
- portada.jpg, central.jpg y la entrada con imágenes

## Validaciones y guardarraíles
- Nunca IA como foto de lugar concreto ni productos de marca.
- Crédito o rótulo de IA en el pie.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-MEDIA`

## MCP opcionales (si el agente los tiene)
- `MCP-WORDPRESS`

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-04-disenador-video|DW-04-disenador-video]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-IMAGENES-PIEZA|SK-IMAGENES-PIEZA]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-04-disenador-video|DW-04-disenador-video]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-MINIATURAS|SK-MINIATURAS]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-SHORT-VERTICAL|SK-SHORT-VERTICAL]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
