---
id: SK-SOLICITUD-RGPD
tipo: skill
nombre: Solicitud de derechos de protección de datos
categoria: Cumplimiento
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-02]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-GMAIL]
---

# SK-SOLICITUD-RGPD · Solicitud de derechos de protección de datos

## Descripción
Tramita solicitudes de acceso, rectificación, supresión, oposición, limitación o portabilidad como encargado del tratamiento.

## Cuándo usarla
Cualquier correo que ejerza un derecho RGPD (etiqueta CWP/rgpd).

## Entradas
- Solicitud
- SOP-09

## Procedimiento
1. Registrar en Comunicaciones y anotar el plazo de 1 mes.
2. Verificar identidad del solicitante.
3. Avisar a HUM-06 y al presidente (responsable).
4. Preparar la respuesta en borrador con la información de los sistemas.

## Salidas
- Expediente RGPD y borrador de respuesta

## Validaciones y guardarraíles
- Nunca entregar datos de terceros.
- Plazo legal: 1 mes.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`

## Nivel de riesgo
Alto: impacto económico o legal (plazos, deudas, acuerdos); revisión humana obligatoria y doble comprobación.

## Notas relacionadas
- [[DW-02-atencion-propietario]]
- [[SK-CERTIFICADO-DEUDA]]
- [[SK-NOTIFICAR-ACUERDOS]]
- [[SK-OBLIGACIONES-FISCALES]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[SOP-09-derechos-rgpd]]
