---
id: SK-PLAN-FORMACION
tipo: skill
nombre: Plan anual de formación
categoria: Control interno
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-07]
mcp_requeridos: [MCP-SHEETS, MCP-DOCS]
---

# SK-PLAN-FORMACION · Plan anual de formación

## Descripción
Mantiene el plan anual de formación del personal y de los agentes/intermediarios, y el registro de actividades formativas (manual §13).

## Cuándo usarla
Inicio de ejercicio (plan), ante una acción formativa (registro) y en la memoria anual.

## Entradas
- Plantilla «plan_formacion», listado de destinatarios, acciones realizadas

## Procedimiento
1. Destinatarios: personal del área, unidades de negocio expuestas, agentes e intermediarios.
2. Contenidos: obligaciones PBC, tipologías, procedimientos, novedades normativas, canal de comunicación de sospechas.
3. Calendario y registro de cada acción (fecha, colectivo, materiales, evaluación/acreditación).
4. Datos de formación para la memoria anual.

## Salidas
- Plan y registro de actividades formativas actualizados

## Validaciones y guardarraíles
- La formación de agentes/intermediarios se acredita con evaluación (manual §13.3).

## MCP requeridos
- `MCP-SHEETS`, `MCP-DOCS`

## Nivel de riesgo
Bajo.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/01-empresa|01-empresa]]
- [[DW-07-obligaciones-informes]]
- [[SK-INFORMES-ANUALES]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[SOP-05-requerimientos-e-informes]]
- [[plan-formacion]]
