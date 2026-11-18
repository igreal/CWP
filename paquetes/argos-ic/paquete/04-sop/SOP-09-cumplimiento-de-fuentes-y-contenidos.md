---
id: SOP-09
nombre: Cumplimiento de fuentes y contenidos
proceso: SOP-09
estado: oficial
pasos:
- key: fuente
  nombre: Revisión de cada fuente nueva
  responsable: DW-22
  skill: revision-cumplimiento
  next:
  - dudas
  autonomia_objetivo: 2
- key: boletin
  nombre: Revisión de cada boletín
  responsable: DW-22
  skill: revision-cumplimiento
  next:
  - dudas
  autonomia_objetivo: 2
- key: dudas
  nombre: Dudas al jurista
  responsable: HUM-06
  skill: null
  next: []
  autonomia_objetivo: 0
---

# SOP-09 · Cumplimiento de fuentes y [[contenidos]]

Licitud de la inteligencia.

| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |
|---|---|---|---|---|---|
| 1 | Revisión de cada fuente nueva | DW-22 | `revision-cumplimiento` | dudas | N2 |
| 2 | Revisión de cada boletín | DW-22 | `revision-cumplimiento` | dudas | N2 |
| 3 | Dudas al jurista | HUM-06 | — (humano) | fin | N0 |

```mermaid
flowchart LR
  fuente["Revisión de cada fuente nueva<br/><small>DW-22</small>"]
  boletin["Revisión de cada boletín<br/><small>DW-22</small>"]
  dudas["Dudas al jurista<br/><small>HUM-06</small>"]
  fuente --> dudas
  boletin --> dudas
```

## Notas relacionadas
- [[DW-22-cumplimiento-fuentes]]
- [[SOP-01-bolet-n-semanal-de-inteligencia]]
- [[SOP-04-alta-de-cliente-competidor-o-fuente]]
- [[SOP-06-resoluci-n-de-predicciones-y-track-record]]
- [[SOP-08-listas-de-distribuci-n-y-bajas]]
