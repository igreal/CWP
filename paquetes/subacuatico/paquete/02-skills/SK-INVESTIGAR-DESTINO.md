---
id: SK-INVESTIGAR-DESTINO
tipo: skill
nombre: Investigar destino
categoria: Investigación
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-02]
mcp_requeridos: [MCP-WEB, MCP-GEO, MCP-OCEANO]
mcp_opcionales: []
---

# SK-INVESTIGAR-DESTINO · Investigar destino

## Descripción
Construye el dossier de un destino de buceo.

## Cuándo usarla
Cuando un agente autorizado (DW-02) necesite: construye el dossier de un destino de buceo.

## Entradas
- Destino

## Procedimiento
1. Temporadas y condiciones.
2. Puntos principales y niveles.
3. Normativa local, reservas marinas y tasas.
4. Logística (acceso, alojamiento tipo, cámara hiperbárica más cercana).
5. Centros y operadores.
6. Riesgos y recomendaciones.

## Salidas
- Dossier de destino

## Validaciones y guardarraíles
- Precios y requisitos con fecha de consulta; marcar como variables.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-WEB`
- `MCP-GEO`
- `MCP-OCEANO`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-02-investigador-documentalista]]
- [[SK-DATOS-OCEANOGRAFICOS]]
- [[SK-FICHA-CENTRO-BUCEO]]
- [[SK-INVESTIGAR-ESPECIE]]
- [[SK-INVESTIGAR-PUNTO-INMERSION]]
- [[MCP-GEO]]
- [[MCP-OCEANO]]
- [[MCP-WEB]]
