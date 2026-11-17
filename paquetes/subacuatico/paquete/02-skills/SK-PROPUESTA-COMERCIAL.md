---
id: SK-PROPUESTA-COMERCIAL
tipo: skill
nombre: Propuesta comercial
categoria: Negocio
version: 1.0.0
estado: borrador
riesgo: bajo
usada_por: [DW-14]
mcp_requeridos: [MCP-ODOO, MCP-RAG]
mcp_opcionales: []
---

# SK-PROPUESTA-COMERCIAL · Propuesta comercial

## Descripción
Prepara propuestas con catálogo, casos y precios.

## Cuándo usarla
Cuando un agente autorizado (DW-14) necesite: prepara propuestas con catálogo, casos y precios.

## Entradas
- Lead cualificado

## Procedimiento
1. Diagnóstico de necesidades.
2. Selección de servicios.
3. Precio según catálogo.
4. Casos y demos (etiquetadas).
5. Próximos pasos.

## Salidas
- Propuesta en borrador

## Validaciones y guardarraíles
- Descuentos fuera de política ⇒ HUM-01.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-ODOO`
- `MCP-RAG`

## Nivel de riesgo
Bajo: error reversible sin efecto frente a terceros.

## Notas relacionadas
- [[DW-14-comercial-partnerships]]
- [[SK-COPY-REDES]]
- [[SK-MEDIA-KIT]]
- [[SK-NEWSLETTER]]
- [[SK-ONBOARDING-CLIENTE]]
- [[MCP-ODOO]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
