---
id: SK-COMUNICADO-VECINOS
tipo: skill
nombre: Comunicado a los propietarios
categoria: Comunicación
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-02, DW-03]
mcp_requeridos: [MCP-DOCS]
mcp_opcionales: [MCP-GMAIL, MCP-SHEETS]
---

# SK-COMUNICADO-VECINOS · Comunicado a los propietarios

## Descripción
Prepara un comunicado general (corte de agua, obra, acuerdo, normas) para tablón y correo.

## Cuándo usarla
Cuando algo afecta a toda la comunidad.

## Entradas
- Asunto, fechas, afectados
- plantilla:comunicado

## Procedimiento
1. Redactar el cuerpo con fechas, horarios y contacto.
2. Generar el documento (`docs_desde_plantilla` «comunicado»).
3. Borrador de correo con destinatarios en CCO (solo propietarios con consentimiento electrónico).
4. Registrar en Comunicaciones (canal: correo y tablón).

## Salidas
- Documento del comunicado
- Borrador de correo

## Validaciones y guardarraíles
- Sin datos personales.
- Revisión de HUM-02 o HUM-04 antes de difundir.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-DOCS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`
- `MCP-SHEETS`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-02-atencion-propietario]]
- [[DW-03-incidencias-siniestros]]
- [[SK-CALENDARIO-OBLIGACIONES]]
- [[SK-INFORME-PRESIDENTE]]
- [[SK-RESPONDER-PROPIETARIO]]
- [[SK-SOLICITAR-PRESUPUESTOS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
