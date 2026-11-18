---
id: SK-RESPONDER-PROPIETARIO
tipo: skill
nombre: Responder a un propietario o presidente
categoria: Atención
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-01, DW-02]
mcp_requeridos: [MCP-GMAIL, MCP-SHEETS]
mcp_opcionales: [MCP-CONTAPLUS, MCP-DOCS]
---

# SK-RESPONDER-PROPIETARIO · Responder a un propietario o presidente

## Descripción
Redacta una respuesta exacta y amable basada en los datos de ContaPlus, el registro y el conocimiento del despacho.

## Cuándo usarla
Consultas de propietarios y presidentes; acuses de recibo.

## Entradas
- Hilo de Gmail
- Registro maestro
- ContaPlus
- KB-ESTILO

## Procedimiento
1. Leer el hilo completo (`gmail_hilo`).
2. Comprobar la identidad: el correo coincide con el del registro para esa propiedad.
3. Reunir los datos necesarios (deuda, incidencia, junta, norma) con las tools.
4. Redactar según `KB-ESTILO`: respuesta en la primera línea, detalle, siguiente paso.
5. Crear el borrador en el hilo (`gmail_crear_borrador` con responder_a_id).
6. Registrar en Comunicaciones con Estado «Borrador».

## Salidas
- Borrador de respuesta en Gmail
- Fila en Comunicaciones

## Validaciones y guardarraíles
- Nunca datos de terceros.
- Nunca compromisos que decide la junta o el presidente.
- Si la identidad no coincide, no se dan datos personales ni de deuda.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-GMAIL`
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-CONTAPLUS`
- `MCP-DOCS`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-01-recepcion-correo]]
- [[DW-02-atencion-propietario]]
- [[SK-COMUNICADO-VECINOS]]
- [[SK-INFORME-PRESIDENTE]]
- [[SK-REVISAR-SEGUROS]]
- [[SK-SOLICITAR-PRESUPUESTOS]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
