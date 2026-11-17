---
id: SK-GESTION-COMUNIDAD
tipo: skill
nombre: Gestión de comunidad
categoria: Distribución
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-10]
mcp_requeridos: [MCP-REDES, MCP-CMS, MCP-RAG]
mcp_opcionales: []
---

# SK-GESTION-COMUNIDAD · Gestión de comunidad

## Descripción
Responde y modera comentarios y mensajes.

## Cuándo usarla
Cuando un agente autorizado (DW-10) necesite: responde y modera comentarios y mensajes.

## Entradas
- Comentario/mensaje

## Procedimiento
1. Clasificar (duda, elogio, crítica, técnica, comercial, queja, spam, abuso).
2. Responder con contenido verificado o derivar.
3. Moderar según política.
4. Detectar crisis.

## Salidas
- Respuesta o derivación

## Validaciones y guardarraíles
- Sin consejo médico; sin discusiones; crisis ⇒ E3.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-REDES`
- `MCP-CMS`
- `MCP-RAG`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-10-publicacion-comunidad]]
- [[SK-MODERAR-RESENAS]]
- [[SK-PROGRAMAR-REDES]]
- [[SK-PUBLICAR-CMS]]
- [[SK-REDACTAR-ARTICULO]]
- [[MCP-CMS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
- [[MCP-REDES]]
