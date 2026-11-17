---
id: SK-PUBLICAR-CMS
tipo: skill
nombre: Publicar en el CMS
categoria: Distribución
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-10]
mcp_requeridos: [MCP-CMS, MCP-DAM]
mcp_opcionales: []
---

# SK-PUBLICAR-CMS · Publicar en el CMS

## Descripción
Publica en [[subacuatico]].com piezas aprobadas con todos sus elementos.

## Cuándo usarla
Cuando un agente autorizado (DW-10) necesite: publica en subacuatico.com piezas aprobadas con todos sus elementos.

## Entradas
- Pieza aprobada
- Activos marcados

## Procedimiento
1. Montar la pieza con activos marcados.
2. Etiqueta y créditos.
3. Metadatos SEO y datos estructurados.
4. Enlaces internos.
5. Programar/publicar y comprobar en vivo.

## Salidas
- URL publicada (`pieza.publicada`)

## Validaciones y guardarraíles
- Solo con `aprobacion.concedida`.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CMS`
- `MCP-DAM`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-10-publicacion-comunidad]]
- [[SK-FICHA-CENTRO-BUCEO]]
- [[SK-GESTION-COMUNIDAD]]
- [[SK-MODERAR-RESENAS]]
- [[SK-PROGRAMAR-REDES]]
- [[MCP-CMS]]
- [[MCP-DAM]]
