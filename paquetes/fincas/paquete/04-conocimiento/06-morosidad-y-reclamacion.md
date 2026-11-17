---
id: KB-MOROSIDAD
tipo: conocimiento-global
nombre: Morosidad y reclamación de deudas de la comunidad
version: 1.0.0
estado: vigente
revisado: 2026-09-28
ambito: DW-06 (obligatorio), DW-02, DW-04
---

# Morosidad y reclamación

## 1. Marco legal

- **Obligación de pago**: art. 9.1.e LPH. La deuda se calcula desde ContaPlus (`contaplus_deudores`, subcuentas 430).
- **Afección real**: el inmueble responde de la deuda del año en curso y de los tres años naturales anteriores, aunque cambie el dueño.
- **Prescripción**: 5 años para las cuotas periódicas (art. 1966.3 CC).
- **Privación de voto**: el moroso no vota en junta si no está al corriente al inicio (art. 15.2); la convocatoria incluye la relación de morosos (art. 16.2).
- **Procedimiento monitorio del art. 21 LPH** (y 812.2.2º LEC):
  1. La **junta aprueba la liquidación** de la deuda.
  2. El secretario emite **certificación del acuerdo** con el Vº Bº del presidente.
  3. Se **notifica** al deudor en la forma del art. 9 (domicilio o, en su defecto, tablón).
  4. Petición inicial de monitorio con la certificación y el justificante de la notificación. Se pueden reclamar los gastos del requerimiento previo.
  5. Si el deudor se opone, el juicio sigue por el cauce correspondiente según cuantía (con abogado y procurador por encima de 2.000 € ⚠ verificar).
- **MASC (Ley Orgánica 1/2025)**: desde el 3/04/2025, para admitir una demanda civil se exige acreditar un intento previo de negociación (medio adecuado de solución de controversias). Hay **debate judicial** sobre si el monitorio de propiedad horizontal está sujeto a este requisito y sobre si basta la notificación del art. 21. Criterio prudente del despacho: **antes de reclamar judicialmente, enviar siempre un requerimiento fehaciente con una propuesta concreta de acuerdo** (plan de pagos o quita de gastos) y un plazo para responder, y conservar la prueba de la recepción. La decisión de demandar y la forma de acreditar el MASC las toma HUM-07.

## 2. Fases internas

| Fase (pestaña Morosidad) | Disparador | Acción | Quién aprueba |
|---|---|---|---|
| **Recordatorio amistoso** | 1 recibo impagado o devuelto (+10 días) | Correo o carta cordial con el detalle y la forma de pago (`TPL-RECORDATORIO`) | HUM-03 (muestreo) |
| **Segundo aviso** | 2 recibos o +45 días | Segundo recordatorio, ofrecimiento de plan de pagos | HUM-03 |
| **Requerimiento previo (MASC)** | 3 recibos, +90 días o deuda ≥ 300 € | Requerimiento fehaciente (burofax) con **propuesta de acuerdo** (`plantilla:requerimiento_pago`) y plazo de 15 días | HUM-03 + HUM-07 |
| **Propuesta a junta (art. 21 LPH)** | Sin acuerdo tras el requerimiento | Punto del orden del día: aprobación de la liquidación y autorización para reclamar judicialmente | HUM-02 |
| **Reclamación judicial** | Liquidación aprobada y notificada | Certificación del acuerdo y traslado a HUM-07 | HUM-01 + HUM-07 |
| **Acuerdo de pago** | El propietario acepta un plan | Seguimiento de cada vencimiento | HUM-03 |
| **Saldada** | Deuda 0 en ContaPlus | Cierre del expediente y comunicación | — |

Los umbrales son del despacho; cada comunidad puede fijar otros en junta (anotarlos en Notas de la pestaña Comunidades).

## 3. Reglas de comunicación con morosos

- Solo con el propio deudor (o su representante acreditado). **Nunca** con vecinos, inquilinos, familiares o empleador.
- Datos exactos: recibos (mes y importe), total, fecha de corte y cuenta de pago de la comunidad.
- Tono firme y respetuoso, sin amenazas ni calificativos. Mencionar las consecuencias legales (privación de voto, reclamación judicial con costas) de forma informativa.
- No aceptar aplazamientos ni quitas: se trasladan a HUM-03 (y a la junta si exceden lo que la junta haya delegado).
- Los pagos comunicados por el deudor no se dan por buenos hasta verlos en el banco / ContaPlus.

## 4. Certificado de deuda para transmisiones (art. 9.1.e LPH)

- Lo pide el propietario vendedor, el comprador o la notaría. Plazo máximo legal: **7 días naturales** desde la solicitud.
- Datos: ContaPlus a la fecha de corte + lotes pendientes de importar + recibos emitidos y no vencidos + derramas aprobadas pendientes de cobro.
- Se genera con `plantilla:certificado_deuda`; lo firma el secretario-administrador con el Vº Bº del presidente. El despacho responde de su exactitud: HUM-03 lo revisa siempre.

## Notas relacionadas
- [[DW-02-atencion-propietario]]
- [[DW-04-juntas-actas]]
- [[DW-06-recibos-morosidad]]
- [[SK-RECLAMACION-DEUDA]]
- [[paquetes/fincas/paquete/04-conocimiento/01-glosario|01-glosario]]
- [[02-normativa-lph]]
- [[SOP-04-morosidad]]
