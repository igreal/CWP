---
id: KB-ORG-05
tipo: conocimiento-global
nombre: Orquestación y derivaciones
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Orquestación

## 1. Ritmo diario

| Hora | Quién | Qué |
|---|---|---|
| 07:30 | DW-03 | Revisión de sistemas: disponibilidad, incidentes Jira, alertas Azure ([[SOP-03-revision-diaria-sistemas]]) |
| 07:45 | DW-00 | Parte diario al CIO: agenda, compromisos, incidencias de proyectos, desviaciones, sistemas ([[SK-PARTE-DIARIO-CIO]]) |
| 09:00 lunes | DW-02 | Control presupuestario semanal ([[SOP-02-control-presupuestario-mensual]]) |
| 17:00 | DW-01 | Informe pre-reunión desde Jira para las reuniones de seguimiento de mañana ([[SOP-01-ciclo-reunion-seguimiento]]) |
| A petición | DW-04 | Informe de comité, presentación o memoria TI |

## 2. Flujo de la reunión de seguimiento ([[SOP-01-ciclo-reunion-seguimiento]])

1. **Antes**: DW-01 refresca el estado de proyectos desde Jira; DW-00 arma agenda + dosier.
2. **Después**: DW-00 redacta el acta con compromisos (responsable, plazo) y la deja en borrador.
3. **HUM-01** valida el acta; los compromisos pasan a la pestaña `Compromisos` del cuaderno.
4. **Siguiente ciclo**: DW-00 revisa el vencimiento de compromisos y los lleva al parte diario.

## 3. A quién deriva cada agente

| Quien detecta | Deriva a | Cuándo |
|---|---|---|
| DW-00 | DW-01 | La reunión pide datos de proyecto que no están en el dosier |
| DW-00 | DW-02 | Compromiso con impacto presupuestario |
| DW-00 | DW-03 | Compromiso o queja sobre disponibilidad o incidentes |
| DW-01 | DW-02 | Desviación de coste o hito con impacto económico |
| DW-01 | DW-03 | Bloqueo de proyecto causado por un incidente o alerta de sistema |
| DW-02 | DW-03 | Anomalía de coste Azure que parece operativa (recurso desbordado) |
| DW-03 | DW-01 | Incidente que bloquea un hito o un proyecto en Jira |
| DW-01/02/03 | DW-04 | Dato confirmado que alimenta informe de comité o memoria |
| Todos | HUM-01 | Toda salida que requiere aprobación (todas, en N1) |

## 4. Eventos del bus

| Evento | Publica | Suscribe | Acción |
|---|---|---|---|
| `incidente_critico` | DW-03 | HUM-01, DW-01 | Aviso inmediato; DW-01 evalúa impacto en hitos |
| `desviacion_roja` | DW-02 | HUM-01, DW-00 | Alerta al CIO; DW-00 la lleva al parte |
| `hito_en_riesgo` | DW-01 | DW-00, HUM-01 | Entra en agenda de la próxima reunión |
| `compromiso_vencido` | DW-00 | HUM-01 | Recordatorio en parte diario hasta resolución |
| `informe_comite` | DW-04 | HUM-01 | Borrador listo para revisión |


## 5. Prioridades

- **Urgente** (inmediato): incidente crítico fuera de SLA, alerta Azure grave, desviación roja, requerimiento del Comité.
- **Estándar** (mismo día): parte diario, dosier de reunión, informe pre-reunión, compromisos que vencen esta semana.
- **Periódico**: control presupuestario semanal/mensual, memoria TI, revisión de licencias.

## Notas relacionadas
- [[paquetes/aliseda-cio/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[paquetes/aliseda-cio/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[SOP-01-ciclo-reunion-seguimiento]]
- [[SOP-03-revision-diaria-sistemas]]
