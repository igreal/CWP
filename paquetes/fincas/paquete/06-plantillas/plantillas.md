---
id: TPL-CATALOGO
tipo: plantillas
nombre: Plantillas de correo y textos tipo
version: 1.0.0
estado: vigente
ambito: DW-01, DW-02, DW-03, DW-04, DW-06, DW-07, DW-09
---

# Plantillas de correo

Variables entre `{{ }}`. Las plantillas de documentos (convocatoria, acta, certificado de deuda, requerimiento de pago, comunicado, informe al presidente) están en Google Docs con alias `plantilla:*` (ver `KB-ORG-06`).

---

## TPL-ACUSE-INCIDENCIA · Acuse de recibo de una incidencia

Asunto: `[{{CP}}] Incidencia {{INC}} · {{RESUMEN}}`

> Estimado/a {{TRATAMIENTO}}:
>
> Hemos registrado su aviso sobre {{RESUMEN}} con la referencia {{INC}} y lo hemos trasladado a nuestro departamento técnico. Le informaremos en cuanto tengamos fecha de visita del profesional.
>
> Si la situación empeora o hay riesgo para personas o bienes, llámenos al {{TELEFONO_URGENCIAS}}.
>
> Un saludo,
> Administración de Fincas Pisuerga

## TPL-PETICION-VISITA · Petición de visita a proveedor

Asunto: `[{{CP}}] {{INC}} · Solicitud de visita: {{RESUMEN}}`

> Buenos días:
>
> Les solicitamos una visita para {{DESCRIPCION}} en {{DIRECCION}} ({{UBICACION}}).
> Contacto para el acceso: {{CONTACTO_ACCESO}}.
> Prioridad: {{PRIORIDAD}}. Les rogamos nos indiquen fecha prevista.
>
> Indiquen la referencia {{INC}} en el parte de trabajo y en la factura, a nombre de {{COMUNIDAD}}, CIF {{CIF}}.
>
> Un saludo,
> Administración de Fincas Pisuerga

## TPL-SOLICITUD-PRESUPUESTO · Solicitud de presupuesto

Asunto: `[{{CP}}] {{PRE}} · Solicitud de presupuesto: {{CONCEPTO}}`

> Buenos días:
>
> Les solicitamos presupuesto para {{CONCEPTO}} en {{DIRECCION}}.
> Alcance: {{ALCANCE}}
> Plazo deseado de ejecución: {{PLAZO}}. Visita previa: {{CONTACTO_ACCESO}}.
> Rogamos presupuesto desglosado con IVA, plazo de ejecución, garantía y validez de la oferta antes del {{FECHA_LIMITE}}, indicando la referencia {{PRE}}.
>
> Un saludo,
> Administración de Fincas Pisuerga

## TPL-PARTE-SINIESTRO · Comunicación de siniestro

Asunto: `Comunicación de siniestro · Póliza {{POLIZA}} · {{COMUNIDAD}}`

> Muy Sres. nuestros:
>
> En nombre de {{COMUNIDAD}} ({{DIRECCION}}), asegurada con la póliza {{POLIZA}}, les comunicamos el siguiente siniestro:
> - Fecha de ocurrencia: {{FECHA_OCURRENCIA}} · Fecha de conocimiento: {{FECHA_CONOCIMIENTO}}
> - Lugar y elemento afectado: {{UBICACION}}
> - Descripción y causa probable: {{DESCRIPCION}}
> - Perjudicados: {{PERJUDICADOS}}
> - Reparación de urgencia: {{URGENCIA}}
> - Contacto para la visita del perito: {{CONTACTO_ACCESO}}
>
> Adjuntamos {{ADJUNTOS}}. Rogamos nos indiquen el número de siniestro.
>
> Atentamente,
> Administración de Fincas Pisuerga

## TPL-RECORDATORIO · Recordatorio amistoso de pago

Asunto: `[{{CP}}] Recibos pendientes · {{PROPIEDAD}}`

> Estimado/a {{TRATAMIENTO}}:
>
> Según la contabilidad de la comunidad, a fecha {{FECHA_CORTE}} figuran pendientes de pago los siguientes recibos de la propiedad {{PROPIEDAD}}: {{DETALLE}}, por un total de {{TOTAL}} €.
>
> Puede abonarlos mediante transferencia a la cuenta de la comunidad {{IBAN}} indicando «{{PROPIEDAD}} recibos pendientes». Si ya los ha abonado, le rogamos que nos envíe el justificante y disculpe las molestias.
>
> Quedamos a su disposición para cualquier aclaración.
>
> Un saludo,
> Administración de Fincas Pisuerga

## TPL-SEGUNDO-AVISO · Segundo aviso de pago

> … Le recordamos que los propietarios que no estén al corriente de pago al inicio de una junta no pueden votar en ella (art. 15.2 LPH). Si le resulta difícil abonar el total, podemos trasladar a la comunidad una propuesta de pago fraccionado: indíquenos qué plazos le serían posibles. …

## TPL-ENVIO-INFORME · Envío del informe mensual al presidente

Asunto: `[{{CP}}] Informe de gestión · {{PERIODO}}`

> Estimado/a {{TRATAMIENTO}}:
>
> Le enviamos el informe de gestión de {{PERIODO}}. En resumen:
> {{RESUMEN_5_LINEAS}}
>
> Necesitamos su decisión sobre: {{DECISIONES}}.
>
> Informe completo: {{ENLACE}}
>
> Un saludo,
> Administración de Fincas Pisuerga

## Notas relacionadas
- [[DW-01-recepcion-correo]]
- [[DW-02-atencion-propietario]]
- [[DW-03-incidencias-siniestros]]
- [[DW-04-juntas-actas]]
- [[DW-06-recibos-morosidad]]
- [[DW-07-proveedores-presupuestos]]
- [[DW-09-informes-cierre]]
- [[SK-PARTE-SINIESTRO]]
- [[08-seguros-y-siniestros]]
- [[09-guia-comunicacion]]
- [[SOP-02-incidencias-y-siniestros]]
