---
id: SK-REVISION-AMBIENTAL
tipo: skill
nombre: Revisión ambiental
categoria: Verificación
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-04]
mcp_requeridos: [MCP-RAG]
mcp_opcionales: []
---

# SK-REVISION-AMBIENTAL · Revisión ambiental

## Descripción
Comprueba que la pieza transmite y muestra buenas prácticas de respeto al medio marino.

## Cuándo usarla
Cuando un agente autorizado (DW-04) necesite: comprueba que la pieza transmite y muestra buenas prácticas de respeto al medio marino.

## Entradas
- Pieza

## Procedimiento
1. Sin contacto con fauna o fondo.
2. Sin alimentación, persecución, acoso o manipulación.
3. Sin recolección.
4. Protección de especies amenazadas y sus ubicaciones.
5. Mensajes de conservación correctos.

## Salidas
- Informe ambiental

## Validaciones y guardarraíles
- Excepciones solo en contenido que explica expresamente lo que NO se debe hacer, con tratamiento visual claro.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RAG`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-04-verificador-cientifico-seguridad]]
- [[SK-REVISION-PUBLICIDAD]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-SEGURIDAD-BUCEO|SK-VERIFICAR-SEGURIDAD-BUCEO]]
- [[SK-VIGILANCIA-ACTUALIDAD]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
