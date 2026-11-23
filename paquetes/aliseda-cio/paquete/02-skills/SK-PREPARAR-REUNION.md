---
id: SK-PREPARAR-REUNION
tipo: skill
nombre: Preparación de reunión de seguimiento
categoria: Coordinación
version: 1.0.0
estado: publicado
riesgo: bajo
usada_por: [DW-00]
mcp_requeridos: [MCP-SHEETS, MCP-DOCS, MCP-M365]
---

# SK-PREPARAR-REUNION · Preparación de reunión de seguimiento

## Descripción
Arma la agenda y el dosier de una reunión de seguimiento: puntos, estado previo, acuerdos pendientes y material de apoyo.

## Cuándo usarla
La víspera de cada reunión de seguimiento ([[SOP-01-ciclo-reunion-seguimiento]]) o cuando HUM-01 convoca una.

## Entradas
- Pestaña `Reuniones` (convocatoria, asistentes, puntos previstos)
- Pestaña `Compromisos` (pendientes y vencidos)
- Informe pre-reunión de DW-01 (proyectos) y alertas de DW-02/DW-03 si procede
- Acta de la reunión anterior (`docs_buscar`/`docs_leer`)

## Procedimiento
1. Localiza la reunión en `Reuniones` y su convocatoria (m365_correo_buscar si falta contexto).
2. Acuerdos pendientes: compromisos abiertos ordenados por responsable y vencimiento.
3. Estado por punto: proyectos (DW-01), presupuesto (DW-02), sistemas (DW-03).
4. Agenda propuesta: repaso compromisos → puntos con novedad → bloqueos → decisiones que pide el CIO → varios.
5. Genera el dosier con `docs_desde_plantilla` (dosier_reunion): agenda, contexto por punto, cifras con fuente, preguntas abiertas.
6. Deja agenda y dosier en borrador para HUM-01.
7. Al cerrar, destila en el área `aprendizajes` (`escribir_conocimiento`) lo que sirva para próximas ejecuciones: cifras clave con su fuente, incidencias encontradas y decisiones — un documento por ejecución en `aprendizajes/<skill>-<fecha>.md`.

## Salidas
- Agenda propuesta (borrador)
- Dosier de reunión (documento, borrador)

## Validaciones y guardarraíles
- Cada dato del dosier con fuente y fecha; lo que falta, marcado «pendiente de …».
- No convoca ni invita a nadie: la agenda sale revisada por HUM-01.
- Sin información confidencial en material que pueda salir a terceros sin visto bueno.

## MCP requeridos
- `MCP-SHEETS`, `MCP-DOCS`, `MCP-M365`

## Nivel de riesgo
Bajo: material interno en borrador.

## Notas relacionadas
- [[DW-00-chief-of-staff]]
- [[SK-ACTA-COMPROMISOS]]
- [[SOP-01-ciclo-reunion-seguimiento]]
- [[06-plantillas]]
