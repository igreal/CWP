---
id: SK-INFORME-PRESIDENTE
tipo: skill
nombre: Informe mensual al presidente
categoria: Informes
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-09]
mcp_requeridos: [MCP-CONTAPLUS, MCP-SHEETS, MCP-DOCS]
mcp_opcionales: [MCP-GMAIL]
---

# SK-INFORME-PRESIDENTE · Informe mensual al presidente

## Descripción
Informe de una página con situación económica, morosidad agregada, incidencias, calendario y decisiones pendientes.

## Cuándo usarla
Mensual, antes del día 10.

## Entradas
- ContaPlus
- Registro maestro
- plantilla:informe_presidente

## Procedimiento
1. Tesorería y fondo de reserva a la fecha de corte.
2. Gastos e ingresos acumulados frente a presupuesto prorrateado.
3. Morosidad agregada (sin nombres).
4. Incidencias del periodo y abiertas.
5. Próximos vencimientos (60 días).
6. Generar documento, PDF y borrador al presidente.

## Salidas
- Informe en Docs y PDF
- Borrador al presidente

## Validaciones y guardarraíles
- Cifras de ContaPlus con fecha de corte.
- Aviso si hay lotes pendientes de importar.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTAPLUS`
- `MCP-SHEETS`
- `MCP-DOCS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-09-informes-cierre]]
- [[SK-COMUNICADO-VECINOS]]
- [[SK-CONTROL-MOROSIDAD]]
- [[SK-PRESUPUESTO-ANUAL]]
- [[SK-REVISAR-SEGUROS]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
