---
id: SOP-01
nombre: Boletín semanal de inteligencia
proceso: SOP-01
estado: oficial
pasos:
- key: barridos
  nombre: Barridos de la semana
  responsable: DW-01…DW-08
  skill: barrido-fuente
  next:
  - triaje
  autonomia_objetivo: 4
- key: triaje
  nombre: Triaje y publicación de señales
  responsable: DW-01…DW-08
  skill: triaje-senales
  next:
  - analisis
  autonomia_objetivo: 4
- key: analisis
  nombre: Análisis semanal
  responsable: DW-11
  skill: analisis-semanal-sector
  next:
  - ach
  autonomia_objetivo: 3
- key: ach
  nombre: Hipótesis y predicciones
  responsable: DW-12
  skill: ach-hipotesis
  next:
  - redteam
  autonomia_objetivo: 3
- key: redteam
  nombre: Abogado del diablo
  responsable: DW-13
  skill: red-team-analisis
  next:
  - redaccion
  autonomia_objetivo: 3
- key: redaccion
  nombre: Redacción y verificación determinista
  responsable: DW-18
  skill: redaccion-boletin
  next:
  - procedencia
  - cumplimiento
  autonomia_objetivo: 3
- key: procedencia
  nombre: Verificación de procedencia
  responsable: DW-23
  skill: verificacion-procedencia
  next:
  - aprobacion
  autonomia_objetivo: 3
- key: cumplimiento
  nombre: Revisión de cumplimiento
  responsable: DW-22
  skill: revision-cumplimiento
  next:
  - aprobacion
  autonomia_objetivo: 2
- key: aprobacion
  nombre: Aprobación del envío
  responsable: HUM-01
  skill: null
  next:
  - envio
  autonomia_objetivo: 0
- key: envio
  nombre: Envío a la lista de distribución
  responsable: DW-18
  skill: envio-boletin
  next: []
  autonomia_objetivo: 3
seguimiento:
  fuente: mcp-ic-difusion:boletines_listar
  estado: estado
  referencia: B-NNNNN
  bloqueo_horas: 48
---

# [[SOP-01]] · Boletín semanal de inteligencia

Salida principal: del barrido al email en la lista de distribución.

| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |
|---|---|---|---|---|---|
| 1 | Barridos de la semana | DW-01…DW-08 | `barrido-fuente` | triaje | N4 |
| 2 | Triaje y publicación de señales | DW-01…DW-08 | `triaje-senales` | analisis | N4 |
| 3 | Análisis semanal | DW-11 | `analisis-semanal-sector` | ach | N3 |
| 4 | Hipótesis y predicciones | DW-12 | `ach-hipotesis` | redteam | N3 |
| 5 | Abogado del diablo | DW-13 | `red-team-analisis` | redaccion | N3 |
| 6 | Redacción y verificación determinista | DW-18 | `redaccion-boletin` | procedencia, cumplimiento | N3 |
| 7 | Verificación de procedencia | DW-23 | `verificacion-procedencia` | aprobacion | N3 |
| 8 | Revisión de cumplimiento | DW-22 | `revision-cumplimiento` | aprobacion | N2 |
| 9 | Aprobación del envío | HUM-01 | — (humano) | envio | N0 |
| 10 | Envío a la lista de distribución | DW-18 | `envio-boletin` | fin | N3 |

```mermaid
flowchart LR
  barridos["Barridos de la semana<br/><small>DW-01…DW-08</small>"]
  triaje["Triaje y publicación de señales<br/><small>DW-01…DW-08</small>"]
  analisis["Análisis semanal<br/><small>DW-11</small>"]
  ach["Hipótesis y predicciones<br/><small>DW-12</small>"]
  redteam["Abogado del diablo<br/><small>DW-13</small>"]
  redaccion["Redacción y verificación determinista<br/><small>DW-18</small>"]
  procedencia["Verificación de procedencia<br/><small>DW-23</small>"]
  cumplimiento["Revisión de cumplimiento<br/><small>DW-22</small>"]
  aprobacion["Aprobación del envío<br/><small>HUM-01</small>"]
  envio["Envío a la lista de distribución<br/><small>DW-18</small>"]
  barridos --> triaje
  triaje --> analisis
  analisis --> ach
  ach --> redteam
  redteam --> redaccion
  redaccion --> procedencia
  redaccion --> cumplimiento
  procedencia --> aprobacion
  cumplimiento --> aprobacion
  aprobacion --> envio
```

## Notas relacionadas
- [[DW-01-vigia-web]]
- [[DW-08-vigia-mercado]]
- [[DW-11-analista-sectorial]]
- [[DW-12-analista-hipotesis]]
- [[DW-13-abogado-del-diablo]]
- [[DW-18-editor-jefe-boletin]]
- [[DW-22-cumplimiento-fuentes]]
- [[DW-23-verificador-procedencia]]
- [[SOP-02-alerta-flash]]
- [[SOP-05-hip-tesis-y-predicciones]]
- [[SOP-06-resoluci-n-de-predicciones-y-track-record]]
- [[SOP-10-informe-trimestral-y-due-diligence-comercial]]
