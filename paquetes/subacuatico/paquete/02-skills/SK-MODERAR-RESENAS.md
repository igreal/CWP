---
id: SK-MODERAR-RESENAS
tipo: skill
nombre: Moderar reseñas
categoria: Directorio
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-12]
mcp_requeridos: [MCP-CMS]
mcp_opcionales: []
---

# SK-MODERAR-RESENAS · Moderar reseñas

## Descripción
Modera reseñas de centros con criterios públicos e imparciales.

## Cuándo usarla
Cuando un agente autorizado (DW-12) necesite: modera reseñas de centros con criterios públicos e imparciales.

## Entradas
- Reseña

## Procedimiento
1. Verificar usuario.
2. Comprobar política (sin insultos, datos personales, conflictos de interés).
3. Publicar/rechazar con motivo.
4. Notificar al centro para derecho de respuesta.

## Salidas
- Reseña moderada

## Validaciones y guardarraíles
- Nunca crear, editar el sentido ni ocultar reseñas legítimas.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CMS`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-12-directorio-centros]]
- [[SK-FICHA-CENTRO-BUCEO]]
- [[SK-GESTION-COMUNIDAD]]
- [[SK-PUBLICAR-CMS]]
- [[SK-REDACTAR-ARTICULO]]
- [[MCP-CMS]]
