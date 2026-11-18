---
id: SK-INVESTIGAR-ESPECIE
tipo: skill
nombre: Investigar especie
categoria: Investigación
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-02]
mcp_requeridos: [MCP-BIODIVERSIDAD, MCP-WEB]
mcp_opcionales: []
---

# SK-INVESTIGAR-ESPECIE · Investigar especie

## Descripción
Construye el dossier de una especie marina.

## Cuándo usarla
Cuando un agente autorizado (DW-02) necesite: construye el dossier de una especie marina.

## Entradas
- Nombre común o científico

## Procedimiento
1. Validar nombre aceptado y sinónimos en WoRMS.
2. Nombres comunes por idioma.
3. Distribución (GBIF/OBIS) y presencia en aguas españolas.
4. Hábitat, rango de profundidad, tamaño, dieta, comportamiento.
5. Rasgos diagnósticos y especies con las que se confunde.
6. Estado de conservación y protección legal.
7. Buenas prácticas de observación.

## Salidas
- Dossier de especie

## Validaciones y guardarraíles
- Observaciones ciudadanas solo como indicio.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-BIODIVERSIDAD`
- `MCP-WEB`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-02-investigador-documentalista]]
- [[SK-FICHA-ESPECIE]]
- [[SK-INVESTIGAR-DESTINO]]
- [[SK-INVESTIGAR-PUNTO-INMERSION]]
- [[SK-VERIFICAR-ESPECIES]]
- [[MCP-BIODIVERSIDAD]]
- [[MCP-WEB]]
