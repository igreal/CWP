---
id: SK-RESPONDER-CONSULTA
tipo: skill
nombre: Responder consultas de negocio
categoria: Comunicación
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-08]
mcp_requeridos: [MCP-GMAIL]
mcp_opcionales: [MCP-M365, MCP-PBC, MCP-DOCS]
---

# SK-RESPONDER-CONSULTA · Responder consultas de negocio

## Descripción
Redacta la respuesta a una consulta de una unidad de negocio, agente o intermediario aplicando el manual PBC.

## Cuándo usarla
Consultas derivadas por DW-01 o encargos de difusión de HUM-02.

## Entradas
- Consulta y su hilo; remitente y unidad
- Manual, normativa, tipologías, checklists

## Procedimiento
1. Identificar la cuestión: documentación, medio de pago, procedimiento, tipología, formación.
2. Responder solo con lo que dice el manual y el conocimiento; herramientas pbc_* para checklist/medio de pago/tipologías.
3. Si implica una operación concreta con posible sospecha: derivar a DW-05 sin revelarlo.
4. Borrador de respuesta + registro en «Consultas».

## Salidas
- Borrador de respuesta registrado

## Validaciones y guardarraíles
- Doctrina nueva o interpretación dudosa → escalar a HUM-02, no improvisar.
- Cero referencias a exámenes, sospechas o comunicaciones a autoridad.

## MCP requeridos
- `MCP-GMAIL`

## Nivel de riesgo
Medio.

## Notas relacionadas
- [[DW-01-recepcion-clasificacion]]
- [[DW-08-consultas-negocio]]
- [[SK-ANALIZAR-PROPUESTA]]
- [[SK-CLASIFICAR-COMUNICACION]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[MCP-M365]]
- [[MCP-PBC]]
- [[SK-RESPONDER-PROPIETARIO]]
