---
id: SK-LICENCIAR-STOCK
tipo: skill
nombre: Licenciar stock sintético
categoria: Activos
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-15]
mcp_requeridos: [MCP-DAM, MCP-ODOO]
mcp_opcionales: []
---

# SK-LICENCIAR-STOCK · Licenciar stock sintético

## Descripción
Prepara colecciones de stock sintético y emite licencias estándar.

## Cuándo usarla
Cuando un agente autorizado (DW-15) necesite: prepara colecciones de stock sintético y emite licencias estándar.

## Entradas
- Activos aprobados
- Solicitud de licencia

## Procedimiento
1. Seleccionar activos aptos (marcados, sin lugares reales engañosos).
2. Aplicar términos de licencia estándar.
3. Borrador de factura/licencia.
4. Registrar licenciatario y usos.

## Salidas
- Licencia emitida (tras aprobación)

## Validaciones y guardarraíles
- La licencia obliga al licenciatario a mantener el marcado y etiquetar.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DAM`
- `MCP-ODOO`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-15-gestor-activos]]
- [[SK-CATALOGAR-ACTIVO]]
- [[SK-FACTURAR-COBRAR]]
- [[SK-QA-VISUAL-IA]]
- [[MCP-DAM]]
- [[MCP-ODOO]]
- [[SOP-08-colaboradores-y-stock]]
