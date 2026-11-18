---
id: SK-DATOS-OCEANOGRAFICOS
tipo: skill
nombre: Datos oceanográficos
categoria: Investigación
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-02]
mcp_requeridos: [MCP-OCEANO]
mcp_opcionales: []
---

# SK-DATOS-OCEANOGRAFICOS · Datos oceanográficos

## Descripción
Obtiene climatologías y previsiones marinas (temperatura del agua, oleaje, corrientes) para piezas y campañas.

## Cuándo usarla
Cuando un agente autorizado (DW-02) necesite: obtiene climatologías y previsiones marinas (temperatura del agua, oleaje, corrientes) para piezas y campañas.

## Entradas
- Zona
- Periodo

## Procedimiento
1. Consultar climatología mensual (serie multianual).
2. Consultar previsión si la pieza es de actualidad.
3. Expresar en rangos, no valores puntuales.

## Salidas
- Tabla por mes con fuente

## Validaciones y guardarraíles
- Nunca presentar una climatología como garantía de condiciones.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-OCEANO`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-02-investigador-documentalista]]
- [[SK-INVESTIGAR-DESTINO]]
- [[SK-INVESTIGAR-PUNTO-INMERSION]]
- [[SK-NEWSLETTER]]
- [[SK-VIGILANCIA-ACTUALIDAD]]
- [[MCP-OCEANO]]
