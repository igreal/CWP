---
id: SOP-03
tipo: procedimiento
nombre: Planificación de emisiones
version: 2.0.0
estado: vigente
propietario: DW-02
aprobador: HUM-04
---

# [[SOP-03]] · Planificación de emisiones

Paso de Pendiente a Planificado con fecha, hora y canales.

| # | Paso | Quién | Skill | Salida | Plazo |
|---|---|---|---|---|---|
| 1 | Leer Pendiente, compromisos Aprobados y conclusiones de horarios | DW-02 | SK-PLANIFICAR-EMISIONES | Candidatas | Diario 09:00 |
| 2 | Calcular huecos de los próximos 14 días | DW-02 | SK-PLANIFICAR-EMISIONES | Huecos | — |
| 3 | Asignar fecha y hora del artículo y crear las emisiones en el calendario | DW-02 | SK-PLANIFICAR-EMISIONES | Emisiones (registros «emision») | — |
| 4 | Marcar Planificado y arrancar producción (DW-08 o DW-03) | DW-02 | SK-TRASPASO-BUS | Backlog + mensaje | — |
| 5 | Replanificar retrasos y devoluciones | DW-02 | SK-PLANIFICAR-EMISIONES | Calendario actualizado | Cuando ocurra |
| 6 | Validar por muestreo el calendario | HUM-04 | — | Correcciones | Semanal |

≥ 48 h entre planificación y publicación (72 h con verificación).

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-02-responsable-planificacion|DW-02-responsable-planificacion]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-PLANIFICAR-EMISIONES|SK-PLANIFICAR-EMISIONES]]
- [[paquetes/2bajocero/kit-base/paquete/05-procedimientos/SOP-01-proceso-publicacion|SOP-01-proceso-publicacion]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-02-responsable-planificacion|DW-02-responsable-planificacion]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-03-planificacion|SOP-03-planificacion]]
