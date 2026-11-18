---
id: SK-COMPARATIVO-PRESUPUESTOS
tipo: skill
nombre: Comparativo de presupuestos
categoria: Proveedores
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-07]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-DOCS]
---

# SK-COMPARATIVO-PRESUPUESTOS · Comparativo de presupuestos

## Descripción
Compara presupuestos homogéneos y recomienda, indicando quién debe decidir y con qué mayoría.

## Cuándo usarla
Con al menos tres presupuestos o vencido el plazo de respuesta.

## Entradas
- Presupuestos recibidos

## Procedimiento
1. Homogeneizar partidas y alcance.
2. Comparar precio con IVA, plazo, garantía, condiciones de pago y valoración.
3. Recomendar razonadamente.
4. Indicar decisor: administrador (urgencia/conservación ordinaria) o junta y mayoría (`KB-MAYORIAS`).
5. Documento o tabla comparativa y aviso a HUM-05.

## Salidas
- Comparativo

## Validaciones y guardarraíles
- No descartar un presupuesto sin motivo escrito.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-DOCS`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-07-proveedores-presupuestos]]
- [[SK-GESTIONAR-INCIDENCIA]]
- [[SK-PRESUPUESTO-ANUAL]]
- [[SK-SOLICITAR-PRESUPUESTOS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[SOP-10-contratacion-proveedor]]
