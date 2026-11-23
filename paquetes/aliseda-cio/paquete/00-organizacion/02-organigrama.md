---
id: KB-ORG-02
tipo: conocimiento-global
nombre: Organigrama y matriz RACI
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Organigrama

Un único humano — **HUM-01, el CIO** — decide y firma todo; 5 Digital Workers organizados en tres planos: la oficina (DW-00 staff, DW-04 comunicación), el gobierno (DW-01 proyectos, DW-02 presupuesto) y las operaciones (DW-03 sistemas).

```mermaid
flowchart TB
  subgraph DIR["Oficina del CIO"]
    HUM01["HUM-01 CIO<br/>Director de Sistemas de Información"]
    DW00["DW-00 Chief of Staff"]
    DW04["DW-04 Comunicación Ejecutiva"]
  end

  subgraph GOB["Gobierno y control"]
    DW01["DW-01 PMO · Proyectos"]
    DW02["DW-02 FinOps · Presupuesto"]
  end

  subgraph OPS["Operaciones"]
    DW03["DW-03 Ops · Control de Sistemas"]
  end

  HUM01 --> DW00 & DW01 & DW02 & DW03 & DW04
```

## Matriz RACI

| Proceso | R (ejecuta) | A (aprueba) | C (consulta) | I (informa) |
|---|---|---|---|---|
| Parte diario al CIO | DW-00 | HUM-01 | DW-01, DW-02, DW-03 | — |
| Preparación de reunión (agenda + dosier) | DW-00 | HUM-01 | DW-01, DW-02, DW-03 (datos) | Asistentes |
| Acta y compromisos | DW-00 (borrador) | HUM-01 | — | Asistentes |
| Estado de proyectos desde Jira | DW-01 | HUM-01 | DW-00 | Reunión de seguimiento |
| Control presupuestario y alertas de desviación | DW-02 | HUM-01 | DW-00 | Reunión de seguimiento |
| Revisión diaria de sistemas e incidentes | DW-03 | HUM-01 | DW-01 (impacto en proyectos) | Parte diario |
| Informe de comité / presentación / memoria TI | DW-04 | HUM-01 | DW-01, DW-02, DW-03 (cifras) | Comité |
| Envío de cualquier comunicación | — | HUM-01 | — | — |
| Crear/comentar/transicionar issues en Jira | — | HUM-01 | — | — |

## Notas relacionadas
- [[paquetes/aliseda-cio/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/aliseda-cio/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[paquetes/aliseda-cio/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[SOP-01-ciclo-reunion-seguimiento]]
