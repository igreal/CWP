---
id: KB-ORG-02
tipo: conocimiento-global
nombre: Organigrama y matriz RACI
version: 1.0.0
estado: demo
ambito: todos los agentes
---

# Organigrama

Dos planos: **responsabilidad** (8 puestos humanos que deciden, certifican y firman) y **ejecución** (17 Digital Workers en seis unidades).

```mermaid
flowchart TB
  HUM01["HUM-01 Dirección General"]

  subgraph CAL["Calidad (GMP)"]
    HUM02["HUM-02 Dirección Técnica y Persona Cualificada (QP)"]
    HUM08["HUM-08 Responsable de Control de Calidad (Laboratorio)"]
    DW04["DW-04 Desviaciones y CAPA"]
    DW05["DW-05 Revisión de Registros de Lote"]
    DW06["DW-06 Control de Cambios"]
    DW07["DW-07 Documentación GxP y SOPs"]
    DW14["DW-14 Resultados de Laboratorio y OOS"]
  end
  subgraph REG["Registros y Regulatorio"]
    HUM03["HUM-03 Dirección de Registros y Asuntos Regulatorios"]
    DW01["DW-01 Vigilancia Regulatoria"]
    DW02["DW-02 Redactor de Dossier CTD"]
    DW03["DW-03 Variaciones y Ciclo de Vida"]
  end
  subgraph FV["Farmacovigilancia e Información Médica"]
    HUM04["HUM-04 Responsable de Farmacovigilancia (QPPV) e Información Médica"]
    DW08["DW-08 Recepción de Casos de Farmacovigilancia"]
    DW09["DW-09 Vigilancia de Literatura Científica"]
    DW13["DW-13 Información Médica"]
  end
  subgraph OPS["Operaciones y Supply Chain"]
    HUM05["HUM-05 Dirección de Operaciones y Supply Chain"]
    DW10["DW-10 Planificación de Demanda y Suministro"]
    DW16["DW-16 Proveedores y Cualificación"]
  end
  subgraph COM["Comercial y Acceso"]
    HUM06["HUM-06 Dirección Comercial y Acceso a Mercado"]
    DW11["DW-11 Licitaciones Hospitalarias"]
    DW12["DW-12 Precios, Financiación y Nomenclátor"]
  end
  subgraph PLAT["Plataforma IA y Datos"]
    HUM07["HUM-07 Responsable de Plataforma IA, Datos y Validación (CSV)"]
    DW00["DW-00 Coordinador de Operaciones Digitales"]
    DW15["DW-15 Integridad de Datos y Auditoría de IA"]
  end

  HUM01 --> HUM02 & HUM03 & HUM04 & HUM05 & HUM06 & HUM07
  HUM02 --> HUM08
  HUM07 --> DW00
  HUM03 --> DW01
  HUM03 --> DW02
  HUM03 --> DW03
  HUM02 --> DW04
  HUM02 --> DW05
  HUM02 --> DW06
  HUM02 --> DW07
  HUM04 --> DW08
  HUM04 --> DW09
  HUM05 --> DW10
  HUM06 --> DW11
  HUM06 --> DW12
  HUM04 --> DW13
  HUM08 --> DW14
  HUM07 --> DW15
  HUM05 --> DW16
```

## Plantilla de Digital Workers

| ID | Nombre | Área | Supervisor | Autonomía máx. |
|---|---|---|---|---|
| DW-00 | Coordinador de Operaciones Digitales | Plataforma | HUM-07 | N2 |
| DW-01 | Vigilancia Regulatoria | Regulatorio | HUM-03 | N3 |
| DW-02 | Redactor de Dossier CTD | Regulatorio | HUM-03 | N1 |
| DW-03 | Variaciones y Ciclo de Vida | Regulatorio | HUM-03 | N1 |
| DW-04 | Desviaciones y CAPA | Calidad | HUM-02 | N1 |
| DW-05 | Revisión de Registros de Lote | Calidad | HUM-02 | N1 |
| DW-06 | Control de Cambios | Calidad | HUM-02 | N1 |
| DW-07 | Documentación GxP y SOPs | Calidad | HUM-02 | N2 |
| DW-08 | Recepción de Casos de Farmacovigilancia | Farmacovigilancia | HUM-04 | N1 |
| DW-09 | Vigilancia de Literatura Científica | Farmacovigilancia | HUM-04 | N2 |
| DW-10 | Planificación de Demanda y Suministro | Operaciones | HUM-05 | N2 |
| DW-11 | Licitaciones Hospitalarias | Comercial | HUM-06 | N1 |
| DW-12 | Precios, Financiación y Nomenclátor | Comercial | HUM-06 | N2 |
| DW-13 | Información Médica | Farmacovigilancia | HUM-04 | N1 |
| DW-14 | Resultados de Laboratorio y OOS | Calidad | HUM-08 | N1 |
| DW-15 | Integridad de Datos y Auditoría de IA | Plataforma | HUM-07 | N2 |
| DW-16 | Proveedores y Cualificación | Operaciones | HUM-05 | N1 |

> DW-05 (revisión de lotes) y DW-15 (integridad de datos) tienen **derecho de veto**. Ningún Digital Worker certifica lotes, evalúa causalidad, clasifica definitivamente una variación ni firma una oferta.

## Notas relacionadas
- [[paquetes/farma-genericos/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[DW-15-integridad-de-datos-y-auditoria-de-ia]]
- [[08-tipos-de-expediente]]
- [[paquetes/subacuatico/paquete/00-organizacion/02-organigrama|02-organigrama]]
