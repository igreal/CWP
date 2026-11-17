---
id: SK-CALENDARIO-OBLIGACIONES
tipo: skill
nombre: Mantener el calendario de obligaciones
categoria: Cumplimiento
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-08]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-GMAIL]
---

# SK-CALENDARIO-OBLIGACIONES · Mantener el calendario de obligaciones

## Descripción
Calcula y vigila las próximas fechas de inspecciones, mantenimientos, seguros, juntas y obligaciones fiscales.

## Cuándo usarla
Semanalmente y al dar de alta una comunidad.

## Entradas
- Comunidades
- Calendario
- KB-MANTENIMIENTO
- KB-FISCALIDAD

## Procedimiento
1. Completar las obligaciones aplicables a cada comunidad.
2. Calcular «Próxima» desde «Última» y la periodicidad.
3. Marcar «Revisar» lo que deba confirmarse (⚠ verificar).
4. Preparar avisos a 30 y 15 días.
5. Marcar «Vencida» y escalar lo vencido.

## Salidas
- Calendario actualizado
- Avisos en borrador

## Validaciones y guardarraíles
- No fijar periodicidades dudosas sin confirmación.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-08-cumplimiento-calendario]]
- [[SK-COMUNICADO-VECINOS]]
- [[SK-REGISTRAR-INCIDENCIA]]
- [[SK-REPARTO-DERRAMA]]
- [[SK-REVISAR-SEGUROS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
