---
id: SK-INVESTIGACION-SEO
tipo: skill
nombre: Investigación SEO
categoria: Estrategia
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-01, DW-11]
mcp_requeridos: [MCP-SEO]
mcp_opcionales: [MCP-WEB]
---

# SK-INVESTIGACION-SEO · Investigación SEO

## Descripción
Identifica palabras clave, intención de búsqueda y oportunidades de contenido nuevo o de actualización.

## Cuándo usarla
Cuando un agente autorizado (DW-01, DW-11) necesite: identifica palabras clave, intención de búsqueda y oportunidades de contenido nuevo o de actualización.

## Entradas
- Tema o lista de URLs
- Idiomas

## Procedimiento
1. Obtener consultas y posiciones actuales.
2. Expandir palabras clave y agrupar por intención.
3. Analizar resultados que posicionan (formato, profundidad).
4. Detectar canibalizaciones y piezas a actualizar.
5. Priorizar por potencial y esfuerzo.

## Salidas
- Informe de oportunidades priorizado

## Validaciones y guardarraíles
- No usar técnicas de manipulación (contenido masivo sin valor, *cloaking*).
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SEO`

## MCP opcionales (si el agente los tiene)
- `MCP-WEB`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-01-estratega-contenidos-seo]]
- [[DW-11-rendimiento-paid-media]]
- [[SK-BRIEFING]]
- [[SK-PLAN-EDITORIAL]]
- [[paquetes/subacuatico/paquete/02-skills/SK-SEO-ONPAGE|SK-SEO-ONPAGE]]
- [[SK-VIGILANCIA-ACTUALIDAD]]
- [[MCP-SEO]]
- [[MCP-WEB]]
