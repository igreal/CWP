---
id: SK-ONBOARDING-CLIENTE
tipo: skill
nombre: Onboarding de cliente
categoria: Negocio
version: 1.0.0
estado: borrador
riesgo: medio
usada_por: [DW-13]
mcp_requeridos: [MCP-ODOO, MCP-CWP-CORE, MCP-FIRMA, MCP-DAM]
mcp_opcionales: []
---

# SK-ONBOARDING-CLIENTE · Onboarding de cliente

## Descripción
Da de alta a un cliente de agencia/Studio siguiendo [[SOP-04]].

## Cuándo usarla
Cuando un agente autorizado (DW-13) necesite: da de alta a un cliente de agencia/Studio siguiendo SOP-04.

## Entradas
- Contrato firmado

## Procedimiento
1. Kick-off y cuestionario de marca.
2. Recoger assets oficiales, autorizaciones de marca y consentimientos.
3. Configurar proyecto en Odoo y CWP.
4. Plan inicial con DW-01.
5. Explicar política de contenido sintético y etiquetado.

## Salidas
- Cliente operativo (`cliente.alta`)

## Validaciones y guardarraíles
- Sin autorizaciones de marca no se produce con su producto.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-ODOO`
- `MCP-CWP-CORE`
- `MCP-FIRMA`
- `MCP-DAM`

## Nivel de riesgo
Medio: error con impacto en el cliente, detectable en revisión.

## Notas relacionadas
- [[DW-13-ejecutivo-cuentas]]
- [[SK-FACTURAR-COBRAR]]
- [[SK-QA-MARCA]]
- [[SK-RESUMIR-PROYECTO]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[MCP-DAM]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-FIRMA|MCP-FIRMA]]
- [[MCP-ODOO]]
- [[SOP-04-onboarding-cliente]]
