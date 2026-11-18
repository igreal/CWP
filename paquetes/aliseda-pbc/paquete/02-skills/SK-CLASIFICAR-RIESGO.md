---
id: SK-CLASIFICAR-RIESGO
tipo: skill
nombre: Clasificación de riesgo EBR
categoria: Propuestas
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-02, DW-04]
mcp_requeridos: [MCP-PBC]
---

# SK-CLASIFICAR-RIESGO · Clasificación de riesgo EBR

## Descripción
Clasifica clientes, agentes y operaciones en riesgo alto/medio/bajo con la matriz EBR del área (Anexo III del manual e informe de autoevaluación).

## Cuándo usarla
En admisión, en cada propuesta y al revisar el perfil por cambios relevantes.

## Entradas
- Factores del interviniente/operación: nacionalidad/residencia, jurisdicción, PRP, estructura societaria, canal, producto, importe, medio de pago, titular real, sector

## Procedimiento
1. Recoger los factores presentes de la documentación (no inventarlos).
2. `pbc_scoring_riesgo` con el JSON de factores y la línea de negocio.
3. Nivel: alto → medidas reforzadas y autorización HUM-01/HUM-02; medio → normales con seguimiento; bajo → normales.
4. Registrar nivel y factores aplicados en el expediente.
5. Reclasificar si el seguimiento continuo revela cambios de riesgo.

## Salidas
- Nivel de riesgo con factores y medidas aplicables

## Validaciones y guardarraíles
- La matriz orienta; la clasificación final la decide una persona.
- PRP y jurisdicciones de riesgo alto siempre reforzadas como mínimo.

## MCP requeridos
- `MCP-PBC`

## Nivel de riesgo
Alto.

## Notas relacionadas
- [[DW-02-admision-mdd]]
- [[DW-04-analisis-propuestas]]
- [[SK-MDD-IDENTIFICACION]]
- [[MCP-PBC]]
- [[02-manual-pbc]]
- [[03-modelo-riesgo]]
- [[SOP-02-admision-y-propuesta]]
