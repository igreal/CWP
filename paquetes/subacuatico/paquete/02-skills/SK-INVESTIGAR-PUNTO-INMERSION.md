---
id: SK-INVESTIGAR-PUNTO-INMERSION
tipo: skill
nombre: Investigar punto de inmersión
categoria: Investigación
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-02]
mcp_requeridos: [MCP-GEO, MCP-OCEANO, MCP-BIODIVERSIDAD, MCP-WEB]
mcp_opcionales: []
---

# SK-INVESTIGAR-PUNTO-INMERSION · Investigar punto de inmersión

## Descripción
Construye el dossier factual de un punto de inmersión.

## Cuándo usarla
Cuando un agente autorizado (DW-02) necesite: construye el dossier factual de un punto de inmersión.

## Entradas
- Nombre y zona del punto

## Procedimiento
1. Localizar y delimitar (coordenadas aproximadas internas).
2. Profundidades, tipo de fondo, relieve, pecios.
3. Condiciones: corrientes, visibilidad y temperatura por mes (climatología).
4. Acceso, nivel recomendado, figura de protección y permisos exigidos.
5. Especies características documentadas.
6. Centros que operan el punto.
7. Fuentes y fecha de cada dato.

## Salidas
- Dossier + propuesta de ficha en KB-PUNTOS-ESPECIES

## Validaciones y guardarraíles
- Coordenadas exactas de pecios protegidos: solo internas y restringidas.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-GEO`
- `MCP-OCEANO`
- `MCP-BIODIVERSIDAD`
- `MCP-WEB`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-02-investigador-documentalista]]
- [[SK-ESQUEMA-PUNTO-INMERSION]]
- [[SK-FICHA-PUNTO-INMERSION]]
- [[SK-INVESTIGAR-DESTINO]]
- [[SK-INVESTIGAR-ESPECIE]]
- [[MCP-BIODIVERSIDAD]]
- [[MCP-GEO]]
- [[MCP-OCEANO]]
- [[MCP-WEB]]
