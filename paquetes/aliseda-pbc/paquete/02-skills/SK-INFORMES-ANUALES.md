---
id: SK-INFORMES-ANUALES
tipo: skill
nombre: Memoria anual y autoevaluación del riesgo
categoria: Control interno
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-07]
mcp_requeridos: [MCP-PBC, MCP-SHEETS, MCP-DOCS]
mcp_opcionales: [MCP-UTILS]
---

# SK-INFORMES-ANUALES · Memoria anual y autoevaluación del riesgo

## Descripción
Prepara la Memoria Anual del área y el Informe de Autoevaluación del Riesgo con los datos del registro y de las pestañas.

## Cuándo usarla
Cierre del ejercicio (memoria y autoevaluación anuales) y estadísticas mensuales de seguimiento.

## Entradas
- `pbc_registro` (operaciones, alertas, resultados)
- Pestañas del registro maestro (exámenes, homologaciones, formación, controles)
- Referencia KB-MEMORIA-2025 y KB-MODELO-RIESGO

## Procedimiento
1. `pbc_registro` accion=estadisticas: por línea — nº de operaciones, importe, riesgo alto/medio/bajo, resultado.
2. Completar con pestañas: screening (alertas por área), exámenes, homologaciones, formación.
3. Memoria (plantilla «memoria_anual»): misiones, funciones, actividades por línea con tablas, screening, exámenes especiales, formación, controles.
4. Autoevaluación (plantilla «autoevaluacion_riesgo»): riesgo inherente por línea y factores, controles aplicados, riesgo residual, debilidades y plan de mejora.
5. Toda cifra con su trazabilidad (de dónde sale); lo que falte, marcado «pendiente».

## Salidas
- Memoria y autoevaluación en borrador para HUM-05 → HUM-02 → OCI

## Validaciones y guardarraíles
- Cero invención de cifras; cada tabla citada a su fuente.
- Documentos con acceso restringido.

## MCP requeridos
- `MCP-PBC`, `MCP-SHEETS`, `MCP-DOCS`

## Nivel de riesgo
Medio.

## Notas relacionadas
- [[DW-07-obligaciones-informes]]
- [[paquetes/aliseda-pbc/paquete/02-skills/SK-PARTE-DIARIO|SK-PARTE-DIARIO]]
- [[SK-PLAN-FORMACION]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[MCP-PBC]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[MCP-UTILS]]
- [[08-memoria-2025]]
- [[paquetes/aliseda-pbc/paquete/06-plantillas/plantillas|plantillas]]
