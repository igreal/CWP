---
id: SOP-06
nombre: Resolución de predicciones y track record
proceso: SOP-06
estado: oficial
pasos:
- key: vencimientos
  nombre: Revisión de vencimientos
  responsable: DW-14
  skill: resolucion-predicciones
  next:
  - aprobacion
  autonomia_objetivo: 2
- key: aprobacion
  nombre: Aprobación de la resolución
  responsable: HUM-02
  skill: null
  next:
  - publicacion
  autonomia_objetivo: 0
- key: publicacion
  nombre: Track record mensual en el boletín
  responsable: DW-18
  skill: redaccion-boletin
  next: []
  autonomia_objetivo: 3
---

# [[SOP-06]] · Resolución de predicciones y track record

Historial público y calibrado.

| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |
|---|---|---|---|---|---|
| 1 | Revisión de vencimientos | DW-14 | `resolucion-predicciones` | aprobacion | N2 |
| 2 | Aprobación de la resolución | HUM-02 | — (humano) | publicacion | N0 |
| 3 | Track record mensual en el boletín | DW-18 | `redaccion-boletin` | fin | N3 |

```mermaid
flowchart LR
  vencimientos["Revisión de vencimientos<br/><small>DW-14</small>"]
  aprobacion["Aprobación de la resolución<br/><small>HUM-02</small>"]
  publicacion["Track record mensual en el boletín<br/><small>DW-18</small>"]
  vencimientos --> aprobacion
  aprobacion --> publicacion
```

## Notas relacionadas
- [[DW-14-predictor-calibracion]]
- [[DW-18-editor-jefe-boletin]]
- [[SOP-01-bolet-n-semanal-de-inteligencia]]
- [[SOP-05-hip-tesis-y-predicciones]]
- [[SOP-09-cumplimiento-de-fuentes-y-contenidos]]
- [[SOP-10-informe-trimestral-y-due-diligence-comercial]]
