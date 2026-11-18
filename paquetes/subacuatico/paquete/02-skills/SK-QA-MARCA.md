---
id: SK-QA-MARCA
tipo: skill
nombre: QA de marca
categoria: Calidad
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-13, DW-16]
mcp_requeridos: [MCP-DAM, MCP-RAG]
mcp_opcionales: []
---

# SK-QA-MARCA · QA de marca

## Descripción
Comprueba la coherencia de una pieza con la guía de marca del medio o del cliente.

## Cuándo usarla
Cuando un agente autorizado (DW-13, DW-16) necesite: comprueba la coherencia de una pieza con la guía de marca del medio o del cliente.

## Entradas
- Pieza
- Guía de marca

## Procedimiento
1. Paleta, tipografía, logotipos, tono.
2. Estilo visual aprobado.
3. Consistencia de personajes/avatares.

## Salidas
- Informe de marca

## Validaciones y guardarraíles
- Usar solo assets oficiales del cliente.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DAM`
- `MCP-RAG`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-13-ejecutivo-cuentas]]
- [[DW-16-control-calidad-visual]]
- [[SK-BRIEFING]]
- [[SK-COPY-REDES]]
- [[SK-ONBOARDING-CLIENTE]]
- [[SK-QA-VISUAL-IA]]
- [[MCP-DAM]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
