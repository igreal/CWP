---
id: SK-PUNTUAR-IDEA
tipo: skill
nombre: Puntuar una idea
categoria: Ideación
version: 2.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-01]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-WORDPRESS]
---

# SK-PUNTUAR-IDEA · Puntuar una idea

## Descripción
Decide si una idea pasa a Pendiente, se queda en Borrador o se descarta.

## Cuándo usarla
Para cada idea candidata.

## Entradas
- Tema, señal, KB-PILARES §Investigación

## Procedimiento
1. Comprobar duplicados con wp_buscar_entradas y en el Backlog.
2. Puntuar 0-3: demanda, intención comercial, encaje con pilar, diferenciación, temporada, coste (inverso).
3. ≥ 9 → Pendiente; 6-8 → Borrador con lo que falta; < 6 → Radar «Vigilar» o «Descartar».

## Salidas
- Puntuación y decisión

## Validaciones y guardarraíles
- Temas sensibles siempre a Borrador y consulta a HUM-02.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-WORDPRESS`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto público.

## Notas relacionadas
- [[paquetes/2bajocero/conocimiento_departamentos/buceo/skills/SK-PUNTUAR-IDEA|SK-PUNTUAR-IDEA]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-CONCLUSIONES|SK-CONCLUSIONES]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-INVESTIGAR-TEMAS|SK-INVESTIGAR-TEMAS]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[paquetes/subacuatico-afiliados/paquete/03-mcp/MCP-WORDPRESS|MCP-WORDPRESS]]
