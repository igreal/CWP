---
id: SK-ESQUEMA-PUNTO-INMERSION
tipo: skill
nombre: Esquema de punto de inmersión
categoria: Visual sintético
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-05]
mcp_requeridos: [MCP-GEO, MCP-COMFYUI, MCP-DAM]
mcp_opcionales: []
---

# SK-ESQUEMA-PUNTO-INMERSION · Esquema de punto de inmersión

## Descripción
Dibuja perfiles y mapas ilustrados de puntos de inmersión a partir de datos verificados.

## Cuándo usarla
Cuando un agente autorizado (DW-05) necesite: dibuja perfiles y mapas ilustrados de puntos de inmersión a partir de datos verificados.

## Entradas
- Dossier del punto
- Batimetría disponible

## Procedimiento
1. Definir vista (perfil, planta, 3D ilustrado).
2. Situar elementos documentados (bajo, pared, pecio, fondeo).
3. Indicar profundidades de referencia.
4. Leyenda y aviso 'esquema orientativo, no apto para navegación'.

## Salidas
- Esquema

## Validaciones y guardarraíles
- Nunca coordenadas de pecios protegidos.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-GEO`
- `MCP-COMFYUI`
- `MCP-DAM`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-05-director-arte-sintetico]]
- [[SK-EDICION-IMAGEN]]
- [[SK-GENERAR-IMAGEN]]
- [[SK-INVESTIGAR-PUNTO-INMERSION]]
- [[SK-PROMPT-ESCENA-SUBACUATICA]]
- [[MCP-COMFYUI]]
- [[MCP-DAM]]
- [[MCP-GEO]]
