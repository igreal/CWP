---
id: KB-ORG-02
tipo: conocimiento-global
nombre: Organigrama y matriz RACI
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Organigrama

Dos planos: **responsabilidad** (7 roles humanos que deciden, firman y responden ante las comunidades y el Colegio) y **ejecución** (10 Digital Workers, coordinados operativamente por DW-00).

```mermaid
flowchart TB
  HUM01["HUM-01 Dirección y Administración<br/>colegiada"]

  subgraph GEST["Gestión de comunidades"]
    HUM02["HUM-02 Gestor/a de comunidades"]
    DW04["DW-04 Juntas y Actas"]
    DW08["DW-08 Cumplimiento y Calendario"]
  end

  subgraph ECO["Área económica"]
    HUM03["HUM-03 Resp. Contabilidad<br/>y Administración económica"]
    DW05["DW-05 Contabilidad<br/>de Comunidades"]
    DW06["DW-06 Recibos y Morosidad"]
    DW09["DW-09 Informes y Cierre<br/>de Ejercicio"]
  end

  subgraph ATE["Atención y oficina"]
    HUM04["HUM-04 Atención al Propietario<br/>y Oficina"]
    DW01["DW-01 Recepción y Clasificación<br/>de Correo"]
    DW02["DW-02 Atención al Propietario"]
  end

  subgraph TEC["Mantenimiento y siniestros"]
    HUM05["HUM-05 Técnico/a de Mantenimiento<br/>y Siniestros"]
    DW03["DW-03 Incidencias y Siniestros"]
    DW07["DW-07 Proveedores y Presupuestos"]
  end

  subgraph PLAT["Plataforma y protección de datos"]
    HUM06["HUM-06 Resp. Plataforma IA<br/>y Protección de Datos"]
    DW00["DW-00 Coordinador<br/>de Operaciones"]
  end

  subgraph JUR["Asesoría jurídica"]
    HUM07["HUM-07 Asesoría Jurídica<br/>(externa)"]
  end

  HUM01 --> HUM02 & HUM03 & HUM04 & HUM05 & HUM06
  HUM01 -.convenio.-> HUM07
  HUM02 --> DW04 & DW08
  HUM03 --> DW05 & DW06 & DW09
  HUM04 --> DW01 & DW02
  HUM05 --> DW03 & DW07
  HUM06 --> DW00
```

## Plantilla de Digital Workers

| ID | Nombre | Área | Supervisor | Autonomía máx. | Fichero |
|---|---|---|---|---|---|
| DW-00 | Coordinador de Operaciones | Plataforma | HUM-06 | N2 | `01-agentes/DW-00-coordinador-operaciones.md` |
| DW-01 | Recepción y Clasificación de Correo | Atención | HUM-04 | N2 | `01-agentes/DW-01-recepcion-correo.md` |
| DW-02 | Atención al Propietario | Atención | HUM-04 | N1 | `01-agentes/DW-02-atencion-propietario.md` |
| DW-03 | Incidencias y Siniestros | Mantenimiento | HUM-05 | N1 | `01-agentes/DW-03-incidencias-siniestros.md` |
| DW-04 | Juntas y Actas | Gestión | HUM-02 | N1 | `01-agentes/DW-04-juntas-actas.md` |
| DW-05 | Contabilidad de Comunidades | Económica | HUM-03 | N1 | `01-agentes/DW-05-contabilidad.md` |
| DW-06 | Recibos y Morosidad | Económica | HUM-03 | N1 | `01-agentes/DW-06-recibos-morosidad.md` |
| DW-07 | Proveedores y Presupuestos | Mantenimiento | HUM-05 | N1 | `01-agentes/DW-07-proveedores-presupuestos.md` |
| DW-08 | Cumplimiento y Calendario | Gestión | HUM-02 | N2 | `01-agentes/DW-08-cumplimiento-calendario.md` |
| DW-09 | Informes y Cierre de Ejercicio | Económica | HUM-03 | N1 | `01-agentes/DW-09-informes-cierre.md` |

## RACI de procesos clave

R = realiza · A = aprueba · C = consultado · I = informado

| Proceso | R | A (humano) | C | I |
|---|---|---|---|---|
| Clasificación del correo entrante | DW-01 | HUM-04 (muestreo) | DW-00 | Agente destino |
| Respuesta a propietario | DW-02 | HUM-04 | DW-06, DW-03 | — |
| Alta y seguimiento de incidencia | DW-03 | HUM-05 | DW-07 | Presidente |
| Parte de siniestro a la aseguradora | DW-03 | HUM-05 | DW-08 | Presidente |
| Solicitud y comparativo de presupuestos | DW-07 | HUM-05 (y junta si procede) | DW-03, DW-09 | Presidente |
| Convocatoria de junta | DW-04 | HUM-02 + firma del presidente | DW-06 (morosos), DW-09 (cuentas) | Propietarios |
| Acta de junta | DW-04 | HUM-02 + firmas presidente y secretario | HUM-07 si hay conflicto | Propietarios |
| Contabilización y lotes a ContaPlus | DW-05 | HUM-03 (importa el lote) | — | DW-09 |
| Conciliación bancaria mensual | DW-05 | HUM-03 | — | DW-00 |
| Control de morosidad | DW-06 | HUM-03 | DW-02 | Presidente |
| Requerimiento de pago / propuesta de acuerdo (MASC) | DW-06 | HUM-03 + HUM-07 | HUM-01 | Presidente |
| Certificado de deuda (art. 9.1.e LPH) | DW-06 | HUM-03 + Vº Bº presidente | DW-05 | Solicitante |
| Calendario de obligaciones e inspecciones | DW-08 | HUM-02 | DW-07 | Presidente |
| Informe al presidente | DW-09 | HUM-03 | DW-06, DW-03, DW-08 | Presidente |
| Liquidación del ejercicio y presupuesto | DW-09 | HUM-03 → junta | DW-05 | Propietarios |
| Solicitud de derechos RGPD | DW-02 | HUM-06 | HUM-07 | — |

## Notas relacionadas
- [[paquetes/fincas/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/fincas/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[14-tipos-de-expediente]]
- [[paquetes/subacuatico/paquete/00-organizacion/02-organigrama|02-organigrama]]
