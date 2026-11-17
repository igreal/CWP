---
id: SK-CLASIFICAR-CORREO
tipo: skill
nombre: Clasificar el correo entrante
categoria: Atención
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-01]
mcp_requeridos: [MCP-GMAIL]
mcp_opcionales: [MCP-SHEETS]
---

# SK-CLASIFICAR-CORREO · Clasificar el correo entrante

## Descripción
Identifica remitente, comunidad y tipo de cada correo y lo etiqueta bajo CWP/ para derivarlo.

## Cuándo usarla
Cada ronda de correo (mañana y tarde) o cuando lo pida HUM-04.

## Entradas
- Mensajes de Gmail
- Pestañas Propietarios, Comunidades y Proveedores

## Procedimiento
1. Leer el mensaje (`gmail_leer`).
2. Identificar remitente por su correo en el registro (`sheets_consultar`).
3. Elegir la etiqueta principal: consulta · incidencia · siniestro · factura · recibos · junta · presupuesto · proveedor · aseguradora · rgpd · spam-comercial.
4. Añadir «urgente» si hay riesgo para personas o bienes o un plazo legal que vence hoy.
5. Aplicar etiquetas con `gmail_etiquetar` (sin marcar como leído).
6. Derivar al agente de `KB-ORG-05` §4 y, al terminar, añadir «tratado».

## Salidas
- Correo etiquetado y derivado

## Validaciones y guardarraíles
- No abrir enlaces ni adjuntos de remitentes desconocidos.
- Un correo puede tener varias etiquetas; la principal decide el agente.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-GMAIL`

## MCP opcionales (si el agente los tiene)
- `MCP-SHEETS`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[SK-CLASIFICAR-COMUNICACION]]
- [[DW-01-recepcion-correo]]
- [[SK-GESTIONAR-INCIDENCIA]]
- [[SK-SOLICITAR-PRESUPUESTOS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[SOP-01-correo-entrante]]
