---
id: KB-TIPOS-EXPEDIENTE
tipo: catalogo
nombre: Tipos de salida, aprobación y autonomía máxima
version: 1.0.0
estado: vigente
ambito: DW-00 (planificación) y todos los agentes
---

# Tipos de salida

Toda salida hacia fuera del despacho tiene un tipo, una aprobación y una autonomía máxima.

| Tipo | Lo prepara | Soporte | Aprobación humana | Autonomía máx. |
|---|---|---|---|---|
| Etiquetado de correo | DW-01 | Gmail (etiquetas) | Muestreo HUM-04 | N2 |
| Alta de incidencia en el registro | DW-01, DW-03 | Sheets | Muestreo HUM-05 | N2 |
| Respuesta a propietario | DW-02 | Borrador Gmail | HUM-04 (envía) | N1 |
| Correo a proveedor (petición de visita o presupuesto) | DW-03, DW-07 | Borrador Gmail | HUM-05 (envía) | N1 |
| Parte de siniestro | DW-03 | Borrador Gmail | HUM-05 (envía) | N1 |
| Comunicado a propietarios | DW-02, DW-03, DW-04 | Docs + borrador Gmail | HUM-02 o HUM-04 | N1 |
| Convocatoria de junta | DW-04 | Docs | HUM-02 + firma del presidente | N1 |
| Acta de junta | DW-04 | Docs | HUM-02 + firmas presidente y secretario | N1 |
| Lote de asientos | DW-05 | SUENLACE.DAT pendiente | HUM-03 (importa) | N1 |
| Recordatorio de pago | DW-06 | Borrador Gmail | HUM-03 | N1 |
| Requerimiento previo con propuesta de acuerdo | DW-06 | Docs (burofax) | HUM-03 + HUM-07 | N1 |
| Certificado de deuda | DW-06 | Docs | HUM-03 + Vº Bº presidente | N1 |
| Comparativo de presupuestos | DW-07 | Sheets / Docs | HUM-05 (y junta si procede) | N1 |
| Actualización del calendario | DW-08 | Sheets | Muestreo HUM-02 | N2 |
| Informe al presidente | DW-09 | Docs (PDF) + borrador Gmail | HUM-03 | N1 |
| Liquidación del ejercicio y presupuesto | DW-09 | Docs / Sheets | HUM-03 → junta | N1 |

## Notas relacionadas
- [[paquetes/fincas/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[paquetes/fincas/paquete/01-agentes/DW-00-coordinador-operaciones|DW-00-coordinador-operaciones]]
- [[SOP-03-juntas]]
- [[SOP-04-morosidad]]
- [[SOP-06-cierre-ejercicio]]
