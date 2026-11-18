---
id: SOP-05
nombre: Hipótesis y predicciones
proceso: SOP-05
estado: oficial
pasos:
- key: pregunta
  nombre: Pregunta de inteligencia
  responsable: DW-11
  skill: analisis-semanal-sector
  next:
  - matriz
  autonomia_objetivo: 3
- key: matriz
  nombre: Matriz ACH
  responsable: DW-12
  skill: ach-hipotesis
  next:
  - objeciones
  autonomia_objetivo: 3
- key: objeciones
  nombre: Objeciones
  responsable: DW-13
  skill: red-team-analisis
  next:
  - prediccion
  autonomia_objetivo: 3
- key: prediccion
  nombre: Registro de predicción
  responsable: DW-12
  skill: registro-predicciones
  next:
  - validacion
  autonomia_objetivo: 3
- key: validacion
  nombre: Validación del analista sénior
  responsable: HUM-02
  skill: null
  next: []
  autonomia_objetivo: 0
---

# [[SOP-05]] · Hipótesis y predicciones

Método ACH y registro calibrado.

| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |
|---|---|---|---|---|---|
| 1 | Pregunta de inteligencia | DW-11 | `analisis-semanal-sector` | matriz | N3 |
| 2 | Matriz ACH | DW-12 | `ach-hipotesis` | objeciones | N3 |
| 3 | Objeciones | DW-13 | `red-team-analisis` | prediccion | N3 |
| 4 | Registro de predicción | DW-12 | `registro-predicciones` | validacion | N3 |
| 5 | Validación del analista sénior | HUM-02 | — (humano) | fin | N0 |

```mermaid
flowchart LR
  pregunta["Pregunta de inteligencia<br/><small>DW-11</small>"]
  matriz["Matriz ACH<br/><small>DW-12</small>"]
  objeciones["Objeciones<br/><small>DW-13</small>"]
  prediccion["Registro de predicción<br/><small>DW-12</small>"]
  validacion["Validación del analista sénior<br/><small>HUM-02</small>"]
  pregunta --> matriz
  matriz --> objeciones
  objeciones --> prediccion
  prediccion --> validacion
```

## Notas relacionadas
- [[DW-11-analista-sectorial]]
- [[DW-12-analista-hipotesis]]
- [[DW-13-abogado-del-diablo]]
- [[SOP-01-bolet-n-semanal-de-inteligencia]]
- [[SOP-04-alta-de-cliente-competidor-o-fuente]]
- [[SOP-06-resoluci-n-de-predicciones-y-track-record]]
- [[SOP-08-listas-de-distribuci-n-y-bajas]]
