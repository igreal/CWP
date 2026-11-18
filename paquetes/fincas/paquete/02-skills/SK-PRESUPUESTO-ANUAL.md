---
id: SK-PRESUPUESTO-ANUAL
tipo: skill
nombre: Propuesta de presupuesto anual
categoria: Informes
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-09]
mcp_requeridos: [MCP-CONTAPLUS, MCP-SHEETS]
mcp_opcionales: [MCP-DOCS]
---

# SK-PRESUPUESTO-ANUAL · Propuesta de presupuesto anual

## Descripción
Propone el presupuesto ordinario del año siguiente y las cuotas resultantes por propiedad.

## Cuándo usarla
Antes de la junta ordinaria.

## Entradas
- Gasto real del año
- Contratos y subidas conocidas
- Coeficientes

## Procedimiento
1. Partir del gasto real por partida.
2. Ajustar por contratos, IPC y decisiones de junta.
3. Añadir la dotación del fondo de reserva (≥ 10 %).
4. Calcular cuotas por propiedad ([[SK-REPARTO-DERRAMA]]).
5. Cuadro en Sheets y resumen para la junta.

## Salidas
- Presupuesto propuesto

## Validaciones y guardarraíles
- Justificar cada variación > 10 % respecto al año anterior.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-CONTAPLUS`
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-DOCS`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-09-informes-cierre]]
- [[SK-COMPARATIVO-PRESUPUESTOS]]
- [[SK-INFORME-PRESIDENTE]]
- [[SK-LIQUIDACION-EJERCICIO]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[SOP-06-cierre-ejercicio]]
