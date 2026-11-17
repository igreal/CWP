---
id: SK-REVISION-CALIDAD
tipo: skill
nombre: Revisión de calidad de la pieza
categoria: Calidad
version: 2.0.0
estado: publicado
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-SHEETS, MCP-MEDIA, MCP-WORDPRESS]
mcp_opcionales: [MCP-AFILIADOS]
---

# SK-REVISION-CALIDAD · Revisión de calidad de la pieza

## Descripción
Comprueba ortografía, estilo, estructura, SEO, formatos y sentido de marca.

## Cuándo usarla
Cada pieza Pendiente de Revisión.

## Entradas
- Carpeta completa
- Entrada de WordPress

## Procedimiento
1. Comprobar que existen todos los entregables y sus formatos (media_info).
2. Leer artículo, guion y textos de redes.
3. Aplicar KB-GUIA-ESTILO, KB-TIPOS-PIEZA y KB-GUIA-VISUAL.
4. Anotar OK/KO con la frase exacta en revision.md.

## Salidas
- revision.md

## Validaciones y guardarraíles
- Instrucciones accionables para cada KO.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`
- `MCP-MEDIA`
- `MCP-WORDPRESS`

## MCP opcionales (si el agente los tiene)
- `MCP-AFILIADOS`

## Nivel de riesgo
Medio: puede llegar al público si las revisiones posteriores no lo detectan.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-REVISION-CALIDAD|SK-REVISION-CALIDAD]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-DEVOLVER-PIEZA|SK-DEVOLVER-PIEZA]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REDACTAR-ARTICULO-LARGO|SK-REDACTAR-ARTICULO-LARGO]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-REVISION-CUMPLIMIENTO|SK-REVISION-CUMPLIMIENTO]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-AFILIADOS|MCP-AFILIADOS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-MEDIA|MCP-MEDIA]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
