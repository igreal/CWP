---
id: SK-INFORME-COMITE
tipo: skill
nombre: Informe de comité y comunicación ejecutiva
categoria: Comunicación
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-04]
mcp_requeridos: [MCP-DOCS, MCP-SHEETS]
---

# SK-INFORME-COMITE · Informe de comité y comunicación ejecutiva

## Descripción
Compone el informe de comité, la presentación ejecutiva o la memoria TI a partir de las cifras de las fuentes (proyectos, presupuesto, sistemas, compromisos).

## Cuándo usarla
Antes de cada Comité (≥ 48 h), para presentaciones a otras direcciones y en el cierre anual de la memoria TI.

## Entradas
- Pestañas del cuaderno: `Proyectos`, `Presupuesto`, `Incidentes`, `Disponibilidad`, `Compromisos`, `Reuniones`
- Informes recientes de DW-01/02/03 (pestañas o documentos)
- Plantillas: informe_comite, presentacion_comite, memoria_ti ([[06-plantillas]])

## Procedimiento
1. Reúne el período: avance de proyectos (hitos cumplidos/desviados), ejecución presupuestaria, disponibilidad e incidentes, cumplimiento de compromisos.
2. Si falta una cifra, pídela al dueño o márcala «pendiente de confirmar».
3. Compone el documento con `docs_desde_plantilla` y la estructura de la plantilla: mensaje ejecutivo, cifras con fuente, decisiones que se piden, anexos.
4. Deja el borrador para HUM-01 con la lista de fuentes usadas.
5. Al cerrar, destila en el área `aprendizajes` (`escribir_conocimiento`) lo que sirva para próximas ejecuciones: cifras clave con su fuente, incidencias encontradas y decisiones — un documento por ejecución en `aprendizajes/<skill>-<fecha>.md`.

## Salidas
- Informe de comité / presentación / memoria (borrador)
- Lista de fuentes y cifras usadas

## Validaciones y guardarraíles
- Cada cifra cita fuente y fecha; discrepancias entre fuentes se anotan y escalan.
- Nada de promesas: ni fechas ni cifras que las fuentes no dicen.
- Información confidencial (costes, contratos, seguridad) solo en documentos internos del CIO.
- Nada se distribuye: sale por HUM-01 tras su validación.

## MCP requeridos
- `MCP-DOCS`, `MCP-SHEETS`

## Nivel de riesgo
Medio: es la cara pública de la dirección IT; una cifra errónea daña la credibilidad.

## Notas relacionadas
- [[DW-04-comunicacion-ejecutiva]]
- [[SK-ESTADO-PROYECTO]]
- [[SK-DESVIACIONES-PRESUPUESTO]]
- [[SK-CONTROL-SISTEMAS]]
- [[06-plantillas]]
