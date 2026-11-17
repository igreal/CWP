---
id: SOP-04
tipo: procedimiento
nombre: Control y reclamación de la morosidad
version: 1.0.0
estado: vigente
propietario: DW-06
aprobador: HUM-03
---

# [[SOP-04]] · Control y reclamación de la morosidad

Detección semanal, recordatorios, requerimiento previo con propuesta de acuerdo y reclamación del art. 21 LPH.

| # | Paso | Quién | Salida | Plazo |
|---|---|---|---|---|
| 1 | Actualizar deudores desde ContaPlus | DW-06 | Pestaña Morosidad | Semanal |
| 2 | Recordatorio amistoso en borrador | DW-06 | Borrador | +10 días del impago |
| 3 | Revisión y envío del recordatorio | HUM-03 | Recordatorio enviado | — |
| 4 | Segundo aviso con ofrecimiento de plan de pagos | DW-06 | Borrador | +45 días |
| 5 | Requerimiento previo con propuesta de acuerdo (MASC) | DW-06 | Requerimiento en Docs | +90 días o ≥ 300 € |
| 6 | Aprobación del requerimiento y envío fehaciente | HUM-03 / HUM-07 | Burofax | — |
| 7 | Sin acuerdo: punto en el orden del día para aprobar la liquidación | DW-04 | Orden del día | Próxima junta |
| 8 | Certificación del acuerdo y notificación al deudor | DW-06 | Certificación | Tras la junta |
| 9 | Decisión de reclamación judicial | HUM-01 / HUM-07 | Encargo a HUM-07 | — |
| 10 | Seguimiento del acuerdo de pago o del procedimiento | DW-06 | Fase actualizada | Semanal |

La deuda solo se comunica al deudor. No se aceptan aplazamientos sin HUM-03.

## Notas relacionadas
- [[DW-06-recibos-morosidad]]
- [[SK-CONTROL-MOROSIDAD]]
- [[SK-RECLAMACION-DEUDA]]
- [[06-morosidad-y-reclamacion]]
- [[14-tipos-de-expediente]]
