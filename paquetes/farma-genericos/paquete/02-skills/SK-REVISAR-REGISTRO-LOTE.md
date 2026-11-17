---
id: SK-REVISAR-REGISTRO-LOTE
tipo: skill
nombre: Revisar registro de lote
categoria: Calidad
version: 1.0.0
estado: demo
riesgo: alto
usada_por:
- DW-05
mcp_requeridos:
- MCP-ERP
- MCP-LIMS
- MCP-QMS
mcp_opcionales: []
---

# SK-REVISAR-REGISTRO-LOTE · Revisar registro de lote

## Descripción
Revisión documental del lote para la Persona Cualificada.

## Cuándo usarla
Cuando un agente autorizado (DW-05) lo necesite.

## Procedimiento
1. Comparar registro con receta maestra.
2. Verificar rendimientos, tiempos y firmas.
3. Cruzar resultados analíticos con especificaciones.
4. Listar desviaciones, cambios y OOS abiertos.
5. Emitir informe de excepciones.

## Validaciones y guardarraíles
- Nada se inventa: todo dato procede de una fuente trazable.
- Respetar siempre KB-ORG-04 y KB-SEGURIDAD-ETICA.

## Nivel de riesgo
Alto

## Notas relacionadas
- [[DW-05-revision-de-registros-de-lote]]
- [[SK-INVESTIGAR-DESVIACION]]
- [[SK-INVESTIGAR-OOS]]
- [[SK-PROPONER-CAPA]]
- [[MCP-ERP]]
- [[MCP-LIMS]]
- [[MCP-QMS]]
- [[SOP-02]]
