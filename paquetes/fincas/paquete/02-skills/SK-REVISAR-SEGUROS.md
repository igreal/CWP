---
id: SK-REVISAR-SEGUROS
tipo: skill
nombre: Revisión de seguros de las comunidades
categoria: Cumplimiento
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-08]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-GMAIL, MCP-DOCS]
---

# SK-REVISAR-SEGUROS · Revisión de seguros de las comunidades

## Descripción
Vigila vencimientos de pólizas y prepara su revisión (capitales, coberturas, siniestralidad).

## Cuándo usarla
60 días antes del vencimiento.

## Entradas
- Comunidades (Seguro, Vto.)
- Incidencias con siniestro

## Procedimiento
1. Listar pólizas que vencen en 60 días.
2. Resumir la siniestralidad del año.
3. Proponer revisión o petición de ofertas a HUM-02.
4. Actualizar Calendario.

## Salidas
- Informe de renovación

## Validaciones y guardarraíles
- No cambiar de póliza ni negociar: lo decide la junta/presidente con HUM-02.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`
- `MCP-DOCS`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-08-cumplimiento-calendario]]
- [[SK-CALENDARIO-OBLIGACIONES]]
- [[SK-INFORME-PRESIDENTE]]
- [[SK-PRESUPUESTO-ANUAL]]
- [[SK-RESPONDER-PROPIETARIO]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
