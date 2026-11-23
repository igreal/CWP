---
id: SK-ACTA-COMPROMISOS
tipo: skill
nombre: Acta de reunión y compromisos
categoria: Coordinación
version: 1.0.0
estado: publicado
riesgo: medio
usada_por: [DW-00]
mcp_requeridos: [MCP-DOCS, MCP-SHEETS]
---

# SK-ACTA-COMPROMISOS · Acta de reunión y compromisos

## Descripción
Redacta el acta de una reunión con sus compromisos (qué, quién, cuándo) y los registra en el cuaderno una vez validada.

## Cuándo usarla
Tras cada reunión de seguimiento ([[SOP-01-ciclo-reunion-seguimiento]]), con las notas o la grabación/transcripción que aporte HUM-01 o un adjunto.

## Entradas
- Notas/transcripción de la reunión (documento o adjunto `m365_adjuntos`/`gmail_adjunto`)
- Agenda validada de la reunión (`docs_buscar`/`docs_leer`)
- Pestañas `Reuniones` y `Compromisos` del cuaderno

## Procedimiento
1. Reúne agenda validada y notas; si faltan notas, pide el material antes de redactar (nunca se inventa el contenido).
2. Redacta el acta con `docs_desde_plantilla` (acta_reunion): fecha, asistentes, puntos tratados, acuerdos, compromisos con responsable y plazo.
3. Propone el alta de cada compromiso en `Compromisos`: qué, responsable, plazo, estado=pendiente, origen=reunión+fecha.
4. Deja el acta en borrador para HUM-01; los compromisos se anexan al cuaderno cuando la valide.
5. Al cerrar, destila en el área `aprendizajes` (`escribir_conocimiento`) lo que sirva para próximas ejecuciones: cifras clave con su fuente, incidencias encontradas y decisiones — un documento por ejecución en `aprendizajes/<skill>-<fecha>.md`.

## Salidas
- Acta en borrador (acta_reunion)
- Filas propuestas para `Compromisos`

## Validaciones y guardarraíles
- Un compromiso solo existe si consta en las notas/la validación: sin compromisos inventados ni interpretados.
- Responsable y plazo explícitos; si la reunión no los fijó, se marca «por confirmar».
- El acta no se distribuye: sale solo por HUM-01 tras su validación.

## MCP requeridos
- `MCP-DOCS`, `MCP-SHEETS`

## Nivel de riesgo
Medio: los compromisos generan obligaciones y seguimiento; un acta errónea compromete la trazabilidad.

## Notas relacionadas
- [[DW-00-chief-of-staff]]
- [[SK-PREPARAR-REUNION]]
- [[SOP-01-ciclo-reunion-seguimiento]]
- [[06-plantillas]]
