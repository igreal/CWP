---
id: SOP-07
nombre: Wargaming
proceso: SOP-07
estado: oficial
pasos:
- key: escenario
  nombre: Escenario
  responsable: HUM-03
  skill: null
  next:
  - perfiles
  autonomia_objetivo: 0
- key: perfiles
  nombre: Perfiles actualizados
  responsable: DW-16
  skill: perfil-doctrina-competidor
  next:
  - simulacion
  autonomia_objetivo: 3
- key: simulacion
  nombre: Simulación en tres rondas
  responsable: DW-17
  skill: wargame
  next:
  - revision
  autonomia_objetivo: 2
- key: revision
  nombre: Revisión del estratega
  responsable: HUM-03
  skill: null
  next: []
  autonomia_objetivo: 0
---

# [[SOP-07]] · Wargaming

Simulación de respuestas de la competencia.

| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |
|---|---|---|---|---|---|
| 1 | Escenario | HUM-03 | — (humano) | perfiles | N0 |
| 2 | Perfiles actualizados | DW-16 | `perfil-doctrina-competidor` | simulacion | N3 |
| 3 | Simulación en tres rondas | DW-17 | `wargame` | revision | N2 |
| 4 | Revisión del estratega | HUM-03 | — (humano) | fin | N0 |

```mermaid
flowchart LR
  escenario["Escenario<br/><small>HUM-03</small>"]
  perfiles["Perfiles actualizados<br/><small>DW-16</small>"]
  simulacion["Simulación en tres rondas<br/><small>DW-17</small>"]
  revision["Revisión del estratega<br/><small>HUM-03</small>"]
  escenario --> perfiles
  perfiles --> simulacion
  simulacion --> revision
```

## Notas relacionadas
- [[DW-16-perfilador-competidores]]
- [[DW-17-arbitro-wargaming]]
- [[SOP-04-alta-de-cliente-competidor-o-fuente]]
- [[SOP-08-listas-de-distribuci-n-y-bajas]]
- [[SOP-09-cumplimiento-de-fuentes-y-contenidos]]
- [[SOP-10-informe-trimestral-y-due-diligence-comercial]]
