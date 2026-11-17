---
id: SK-TRADUCIR-ADAPTAR
tipo: skill
nombre: Traducir y adaptar
categoria: Localización
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-08]
mcp_requeridos: [MCP-RAG]
mcp_opcionales: [MCP-BIODIVERSIDAD]
---

# SK-TRADUCIR-ADAPTAR · Traducir y adaptar

## Descripción
Traduce y adapta [[contenidos]] de buceo a otros idiomas.

## Cuándo usarla
Cuando un agente autorizado (DW-08) necesite: traduce y adapta contenidos de buceo a otros idiomas.

## Entradas
- Texto aprobado
- Idioma de destino

## Procedimiento
1. Aplicar glosario multilingüe.
2. Nombres vernáculos validados; científico intacto.
3. Adaptar expresiones y ejemplos.
4. Palabras clave locales.
5. Control de longitudes (subtítulos, UI).

## Salidas
- Versión localizada

## Validaciones y guardarraíles
- Sin cambios de hechos.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-RAG`

## MCP opcionales (si el agente los tiene)
- `MCP-BIODIVERSIDAD`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-08-localizacion]]
- [[SK-CATALOGAR-ACTIVO]]
- [[SK-FICHA-ESPECIE]]
- [[SK-REDACTAR-ARTICULO]]
- [[SK-SUBTITULADO]]
- [[MCP-BIODIVERSIDAD]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
