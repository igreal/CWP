---
id: SK-FICHA-CENTRO-BUCEO
tipo: skill
nombre: Ficha de centro de buceo
categoria: Directorio
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-12]
mcp_requeridos: [MCP-CMS, MCP-GEO, MCP-WEB]
mcp_opcionales: []
---

# SK-FICHA-CENTRO-BUCEO · Ficha de centro de buceo

## Descripción
Crea, verifica y actualiza fichas de centros de buceo.

## Cuándo usarla
Cuando un agente autorizado (DW-12) necesite: crea, verifica y actualiza fichas de centros de buceo.

## Entradas
- Datos del centro o solicitud

## Procedimiento
1. Verificar existencia y contacto.
2. Comprobar afiliaciones declaradas en fuentes públicas.
3. Normalizar servicios y cursos.
4. Geocodificar y enlazar puntos y destino.
5. Publicar/actualizar y fijar fecha de revisión.

## Salidas
- Ficha publicada

## Validaciones y guardarraíles
- Ficha destacada marcada; no altera información.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CMS`
- `MCP-GEO`
- `MCP-WEB`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-12-directorio-centros]]
- [[SK-INVESTIGAR-DESTINO]]
- [[SK-MODERAR-RESENAS]]
- [[SK-PUBLICAR-CMS]]
- [[MCP-CMS]]
- [[MCP-GEO]]
- [[MCP-WEB]]
- [[SOP-06-directorio-centros]]
