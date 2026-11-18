---
id: SK-GESTIONAR-INCIDENCIA
tipo: skill
nombre: Gestionar una incidencia hasta su cierre
categoria: Mantenimiento
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-03]
mcp_requeridos: [MCP-SHEETS, MCP-GMAIL]
mcp_opcionales: [MCP-DOCS]
---

# SK-GESTIONAR-INCIDENCIA · Gestionar una incidencia hasta su cierre

## Descripción
Lleva la incidencia por sus estados: proveedor, visita, reparación, confirmación y cierre.

## Cuándo usarla
Incidencias abiertas o en curso.

## Entradas
- Incidencia
- Proveedores
- Hilo de Gmail

## Procedimiento
1. Elegir proveedor con contrato para la categoría y la comunidad.
2. Borrador de petición de visita con los datos de acceso y la referencia.
3. Actualizar Estado (En curso / Pendiente proveedor / Pendiente aseguradora / Pendiente junta).
4. Informar a quien avisó en cada cambio relevante.
5. Al terminar, «Resuelta»; «Cerrada» tras conformidad o 7 días sin respuesta.
6. Si requiere presupuesto, derivar a DW-07.

## Salidas
- Incidencia actualizada
- Borradores a proveedor y a quien avisó

## Validaciones y guardarraíles
- No encargar trabajos: HUM-05 envía o autoriza.
- Riesgo para personas o bienes: E3 inmediato.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`
- `MCP-GMAIL`

## MCP opcionales (si el agente los tiene)
- `MCP-DOCS`

## Nivel de riesgo
Medio: error con impacto en un propietario o proveedor, detectable en la revisión humana.

## Notas relacionadas
- [[DW-03-incidencias-siniestros]]
- [[SK-CLASIFICAR-CORREO]]
- [[SK-PARTE-SINIESTRO]]
- [[SK-REGISTRAR-INCIDENCIA]]
- [[SK-SOLICITAR-PRESUPUESTOS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
