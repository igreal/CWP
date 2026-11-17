---
id: SK-CATALOGAR-ACTIVO
tipo: skill
nombre: Catalogar activo
categoria: Activos
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-15]
mcp_requeridos: [MCP-DAM]
mcp_opcionales: [MCP-BIODIVERSIDAD]
---

# SK-CATALOGAR-ACTIVO · Catalogar activo

## Descripción
Cataloga cualquier activo con origen, derechos, procedencia y descriptores.

## Cuándo usarla
Cuando un agente autorizado (DW-15) necesite: cataloga cualquier activo con origen, derechos, procedencia y descriptores.

## Entradas
- Activo

## Procedimiento
1. Origen y licencia.
2. Especies (ID), lugar, profundidad, técnica.
3. Palabras clave multilingües.
4. Estado y vínculos a piezas.
5. Detección de duplicados.

## Salidas
- Activo catalogado

## Validaciones y guardarraíles
- Sin origen ⇒ cuarentena.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DAM`

## MCP opcionales (si el agente los tiene)
- `MCP-BIODIVERSIDAD`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-15-gestor-activos]]
- [[SK-LICENCIAR-STOCK]]
- [[SK-PROCEDENCIA-C2PA]]
- [[SK-STORYBOARD]]
- [[SK-TRADUCIR-ADAPTAR]]
- [[MCP-BIODIVERSIDAD]]
- [[MCP-DAM]]
