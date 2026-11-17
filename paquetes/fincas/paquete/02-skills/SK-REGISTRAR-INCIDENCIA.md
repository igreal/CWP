---
id: SK-REGISTRAR-INCIDENCIA
tipo: skill
nombre: Registrar una incidencia
categoria: Mantenimiento
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-01, DW-03]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: [MCP-GMAIL]
---

# SK-REGISTRAR-INCIDENCIA · Registrar una incidencia

## Descripción
Da de alta una incidencia en el registro con ID, comunidad, categoría, prioridad y origen.

## Cuándo usarla
Aviso de avería, daño o problema en elementos comunes.

## Entradas
- Correo o nota del aviso

## Procedimiento
1. Buscar incidencias abiertas de la misma comunidad y descripción parecida para no duplicar.
2. Calcular el siguiente ID (INC-AAAA-nnnn) consultando la pestaña.
3. Clasificar categoría y prioridad (`KB-MANTENIMIENTO` §3).
4. `sheets_anexar_fila` en Incidencias: Estado «Abierta», Origen, Mensaje Gmail, Responsable DW-03, Última actualización {{ahora}}.
5. Acuse de recibo en borrador con la referencia.

## Salidas
- Incidencia registrada
- Acuse en borrador

## Validaciones y guardarraíles
- Una incidencia por problema; varios avisos del mismo problema se anotan en la existente.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- `MCP-GMAIL`

## Nivel de riesgo
Bajo: error interno, se corrige sin impacto en terceros.

## Notas relacionadas
- [[DW-01-recepcion-correo]]
- [[DW-03-incidencias-siniestros]]
- [[SK-CALENDARIO-OBLIGACIONES]]
- [[SK-GESTIONAR-INCIDENCIA]]
- [[SK-HOMOLOGAR-PROVEEDOR]]
- [[paquetes/fincas/paquete/02-skills/SK-PARTE-DIARIO|SK-PARTE-DIARIO]]
- [[paquetes/fincas/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
