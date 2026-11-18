---
id: SK-PARTE-SINIESTRO
tipo: skill
nombre: Preparar un parte de siniestro
categoria: Mantenimiento
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-03]
mcp_requeridos: [MCP-GMAIL, MCP-SHEETS]
mcp_opcionales: [MCP-DOCS]
---

# SK-PARTE-SINIESTRO · Preparar un parte de siniestro

## Descripción
Prepara la comunicación del siniestro a la aseguradora de la comunidad en plazo y con los datos completos.

## Cuándo usarla
Daños que pueden estar cubiertos por la póliza (`KB-SEGUROS` §2).

## Entradas
- Incidencia
- Pestaña Comunidades (Seguro)
- Fotos y facturas de urgencia

## Procedimiento
1. Confirmar compañía y nº de póliza de la comunidad.
2. Reunir fecha de ocurrencia y de conocimiento, causa probable, daños, afectados y contactos.
3. Borrador del parte a la aseguradora con los adjuntos disponibles.
4. Actualizar la incidencia: Siniestro «Sí» o «Posible», Estado «Pendiente aseguradora».
5. Avisar a HUM-05 del plazo (7 días desde el conocimiento salvo póliza).

## Salidas
- Borrador del parte
- Incidencia actualizada

## Validaciones y guardarraíles
- No afirmar cobertura sin haber leído la póliza.
- No comprometer indemnizaciones con los afectados.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-GMAIL`
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-DOCS`

## Nivel de riesgo
Alto: impacto económico o legal (plazos, deudas, acuerdos); revisión humana obligatoria y doble comprobación.

## Notas relacionadas
- [[DW-03-incidencias-siniestros]]
- [[SK-CONTROL-MOROSIDAD]]
- [[SK-GESTIONAR-INCIDENCIA]]
- [[SK-NOTIFICAR-ACUERDOS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[08-seguros-y-siniestros]]
