---
id: PLANTILLAS
tipo: conocimiento-global
nombre: Plantillas de documento de la oficina
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Plantillas de documento

Documentos que `docs_desde_plantilla` genera con estas estructuras. Cada salida es borrador para revisión de HUM-01.

## dosier_reunion

- Encabezado: reunión, fecha, hora, asistentes, convocante.
- Agenda propuesta con tiempo por punto.
- Compromisos pendientes y vencidos (responsable, plazo, estado).
- Contexto por punto: estado, cifras con fuente, preguntas abiertas.
- Decisiones que se piden al CIO.
- Anexos: informes de referencia (proyectos, presupuesto, sistemas).

## acta_reunion

- Reunión, fecha, asistentes y ausencias.
- Puntos tratados con resumen de lo expuesto.
- Acuerdos alcanzados.
- Compromisos: qué, responsable, plazo, estado inicial.
- Temas aplazados y próxima reunión.
- Validación (rellena la persona): firma del CIO y fecha.

## informe_estado_proyecto

- Resumen ejecutivo: semáforo global y principales riesgos.
- Por proyecto: estado, % avance, hito próximo y desviación en días, bloqueos con causa, acciones propuestas.
- Tabla de hitos del período con compromiso vs previsto.
- Propuesta de puntos de agenda para la reunión.
- Fuentes: JQL y fecha de consulta por proyecto.

## informe_desviaciones

- Resumen ejecutivo: semáforo por capítulo.
- Por partida: presupuesto, pro-rata, real, comprometido, desviación % y umbral.
- Detalle rojo/ámbar: causa, proyección de cierre, acción propuesta.
- Especial: costes Azure, ejecución ION (con fecha de exportación), licencias.
- Fuentes y fechas de cada cifra.

## informe_control_sistemas

- Disponibilidad del mes por sistema crítico vs SLA.
- Incidentes abiertos: criticidad, antigüedad, responsable, estado.
- Alertas Azure activas.
- Tendencia de tickets: volumen, tipos, focos recurrentes.
- Acciones propuestas y lo que necesita decisión del CIO.

## informe_comite

- Mensaje ejecutivo (3-5 líneas).
- Avance del plan y proyectos: hitos cumplidos y desviados.
- Presupuesto: ejecutado vs previsto, desviaciones relevantes.
- Sistemas: disponibilidad, incidentes destacados.
- Decisiones que se piden al Comité.
- Anexos con fuentes y fechas.

## presentacion_comite

- Diapositiva 1: titular y período.
- Semáforo global: proyectos, presupuesto, sistemas.
- 1 diapositiva por bloque con la cifra clave y su fuente.
- Cierre: decisiones pedidas y próximos hitos.

## memoria_ti

- Misión y ámbito de la dirección IT.
- Actividad del año: proyectos entregados, en curso y aplazados.
- Inversión ejecutada vs presupuestada por capítulo.
- Disponibilidad anual de sistemas críticos e incidentes destacados.
- Contratos y licencias relevantes.
- Lecciones y líneas del próximo año.

## Notas relacionadas
- [[SK-PREPARAR-REUNION]]
- [[SK-ACTA-COMPROMISOS]]
- [[SK-INFORME-COMITE]]
- [[DW-04-comunicacion-ejecutiva]]
