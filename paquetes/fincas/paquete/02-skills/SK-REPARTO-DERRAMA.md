---
id: SK-REPARTO-DERRAMA
tipo: skill
nombre: Reparto de derramas y presupuestos por coeficientes
categoria: Recibos
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-06, DW-09]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-CONTAPLUS]
---

# SK-REPARTO-DERRAMA · Reparto de derramas y presupuestos por coeficientes

## Descripción
Calcula el importe por propiedad de una derrama o presupuesto según coeficientes (o el criterio acordado).

## Cuándo usarla
Derramas aprobadas en junta y presupuestos anuales.

## Entradas
- Importe total y criterio de reparto (acta)
- Coeficientes de Propietarios

## Procedimiento
1. Obtener coeficientes de la comunidad.
2. Aplicar el criterio (coeficiente, partes iguales, exclusiones acordadas).
3. Redondear a céntimos y ajustar la diferencia en la mayor cuota.
4. Escribir el cuadro (`sheets_escribir_rango`) y el calendario de pagos.

## Salidas
- Cuadro de reparto

## Validaciones y guardarraíles
- La suma del reparto = importe aprobado.
- Exclusiones solo si constan en acta o estatutos.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-CONTAPLUS`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-06-recibos-morosidad]]
- [[DW-09-informes-cierre]]
- [[SK-CALENDARIO-OBLIGACIONES]]
- [[SK-COMPARATIVO-PRESUPUESTOS]]
- [[SK-OBLIGACIONES-FISCALES]]
- [[SK-RESPONDER-PROPIETARIO]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
