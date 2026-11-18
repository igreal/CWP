---
id: KB-ORG-05
tipo: politica-plataforma
nombre: Orquestación y circuito de trabajo
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Orquestación

## 1. Modelo

- **Coordinada** por DW-00: parte diario, priorización, reparto y desbloqueo.
- **Coreografiada** por eventos en el circuito estándar: el correo entra por DW-01, que clasifica y deriva; cada agente publica su evento al terminar y el siguiente reacciona.

DW-00 no produce: enruta, vigila plazos y escala.

## 2. Objeto de trabajo: el expediente

Todo trabajo se refiere a un expediente con identificador estable, que se guarda en el registro maestro:

| Tipo | Prefijo | Pestaña del registro |
|---|---|---|
| Incidencia o siniestro | `INC-AAAA-nnnn` | Incidencias |
| Junta | `JUN-AAAA-nnn` | Juntas |
| Deuda de propietario | `MOR-<com>-<propiedad>` | Morosidad |
| Presupuesto | `PRE-AAAA-nnnn` | Presupuestos |
| Comunicación | `COM-AAAA-nnnn` | Comunicaciones |
| Obligación periódica | `CAL-<com>-nn` | Calendario |

Las comunidades se identifican como `CP-nnn` (pestaña Comunidades) y cada una tiene su empresa en ContaPlus (columna «Empresa ContaPlus»).

## 3. Circuito estándar

```mermaid
flowchart LR
  A[Correo entrante<br/>Gmail] --> B[DW-01<br/>clasifica y etiqueta]
  B -->|consulta| C[DW-02<br/>respuesta en borrador]
  B -->|avería / siniestro| D[DW-03<br/>incidencia]
  D -->|necesita proveedor| E[DW-07<br/>presupuestos]
  B -->|factura| F[DW-05<br/>contabilidad]
  B -->|recibo / deuda| G[DW-06<br/>morosidad]
  B -->|junta| H[DW-04<br/>juntas y actas]
  C & D & E & F & G & H --> R{Revisión<br/>humana}
  R -->|aprobado| S[Persona envía,<br/>firma o importa]
  R -->|cambios| B
```

## 4. Eventos del bus

| Evento | Publica | Suscriptores | Acción |
|---|---|---|---|
| `correo.clasificado` | DW-01 | DW-02, DW-03, DW-04, DW-05, DW-06, DW-07 | Tratar el correo según su etiqueta |
| `incidencia.abierta` | DW-01 / DW-03 | DW-03, DW-00 | Alta, primera respuesta y proveedor |
| `incidencia.necesita_presupuesto` | DW-03 | DW-07 | Solicitar presupuestos |
| `presupuestos.comparados` | DW-07 | DW-03, HUM-05 | Decisión de encargo o paso a junta |
| `siniestro.comunicado` | DW-03 | DW-08, DW-00 | Seguimiento con la aseguradora |
| `factura.recibida` | DW-01 | DW-05 | Contabilizar en lote |
| `lote.preparado` | DW-05 | HUM-03 | Revisar e importar en ContaPlus |
| `pago.recibido` | DW-05 | DW-06 | Actualizar morosidad |
| `deuda.fase_cambiada` | DW-06 | DW-02, DW-04, DW-00 | Respuesta al propietario, orden del día |
| `junta.convocada` | DW-04 | DW-06, DW-09, DW-00 | Relación de morosos, cuentas y presupuesto |
| `acta.firmada` | DW-04 | DW-06, DW-07, DW-08, DW-09 | Ejecutar acuerdos (derramas, obras, cargos) |
| `obligacion.vence` | DW-08 | DW-07, DW-00 | Encargar inspección o renovar |
| `informe.listo` | DW-09 | HUM-03 | Revisar y enviar al presidente |
| `derechos.solicitud` | DW-01 | DW-02, HUM-06 | Procedimiento RGPD (SOP-09) |

## 5. Protocolo de traspaso

Todo traspaso incluye: expediente (`INC-…`, `JUN-…`), comunidad (`CP-…`), id del correo de origen si lo hay, qué se ha hecho, qué se espera y la fecha límite. Sin respuesta en 4 h hábiles, DW-00 reasigna o escala.

## 6. Prioridades

1. **Urgente (E3)**: riesgo para personas o bienes, plazo legal que vence hoy (impugnación, notificación de acuerdos, requerimiento), brecha de datos.
2. **Alta**: incidencias con daños, siniestros, juntas convocadas en los próximos 7 días, certificados de deuda para una compraventa.
3. **Normal**: consultas de propietarios, facturas, conciliación, presupuestos.
4. **Baja**: informes periódicos, mejoras del registro.

Plazo de primera respuesta a un propietario: 1 día hábil (urgencias: mismo día).

## Notas relacionadas
- [[paquetes/farma-genericos/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[paquetes/fincas/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[10-registro-maestro]]
- [[SOP-03-juntas]]
