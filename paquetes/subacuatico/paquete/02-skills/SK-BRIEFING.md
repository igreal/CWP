---
id: SK-BRIEFING
tipo: skill
nombre: Redactar brief
categoria: Estrategia
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-01, DW-13]
mcp_requeridos: [MCP-CWP-CORE, MCP-RAG]
mcp_opcionales: []
---

# SK-BRIEFING · Redactar brief

## Descripción
Redacta el brief completo de una pieza o proyecto.

## Cuándo usarla
Cuando un agente autorizado (DW-01, DW-13) necesite: redacta el brief completo de una pieza o proyecto.

## Entradas
- Idea o petición (medio o cliente)
- Contexto

## Procedimiento
1. Objetivo y audiencia.
2. Mensaje y ángulo.
3. Palabras clave.
4. Estructura propuesta.
5. Necesidades visuales y sonoras, indicando real/sintético y lugar real si aplica.
6. Idiomas y canales.
7. ¿Patrocinado/afiliación?
8. Aprobador y fecha.

## Salidas
- Brief estructurado (`brief.aprobado` tras aprobación)

## Validaciones y guardarraíles
- Todo brief de cliente coherente con el alcance presupuestado.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CWP-CORE`
- `MCP-RAG`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-01-estratega-contenidos-seo]]
- [[DW-13-ejecutivo-cuentas]]
- [[SK-INVESTIGACION-SEO]]
- [[SK-REDACTAR-COMUNICACION]]
- [[SK-RESUMIR-PROYECTO]]
- [[SK-VIGILANCIA-ACTUALIDAD]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
