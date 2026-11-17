---
id: SOP-10
nombre: Informe trimestral y due diligence comercial
proceso: SOP-10
estado: oficial
pasos:
- key: encargo
  nombre: Encargo
  responsable: HUM-05
  skill: null
  next:
  - perfiles
  autonomia_objetivo: 0
- key: perfiles
  nombre: Perfiles y posición
  responsable: DW-16
  skill: perfil-doctrina-competidor
  next:
  - analisis
  autonomia_objetivo: 3
- key: analisis
  nombre: Análisis y wargame
  responsable: DW-11
  skill: analisis-semanal-sector
  next:
  - redaccion
  autonomia_objetivo: 3
- key: redaccion
  nombre: Redacción tipo deep_dive/dd
  responsable: DW-18
  skill: deep-dive-trimestral
  next:
  - procedencia
  autonomia_objetivo: 3
- key: procedencia
  nombre: Verificación
  responsable: DW-23
  skill: verificacion-procedencia
  next:
  - aprobacion
  autonomia_objetivo: 3
- key: aprobacion
  nombre: Aprobación
  responsable: HUM-01
  skill: null
  next:
  - envio
  autonomia_objetivo: 0
- key: envio
  nombre: Envío
  responsable: DW-18
  skill: envio-boletin
  next: []
  autonomia_objetivo: 3
---

# SOP-10 · Informe trimestral y due diligence comercial

Entregables profundos para dirección o fondos.

| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |
|---|---|---|---|---|---|
| 1 | Encargo | HUM-05 | — (humano) | perfiles | N0 |
| 2 | Perfiles y posición | DW-16 | `perfil-doctrina-competidor` | analisis | N3 |
| 3 | Análisis y [[wargame]] | DW-11 | `analisis-semanal-sector` | redaccion | N3 |
| 4 | Redacción tipo deep_dive/dd | DW-18 | `deep-dive-trimestral` | procedencia | N3 |
| 5 | Verificación | DW-23 | `verificacion-procedencia` | aprobacion | N3 |
| 6 | Aprobación | HUM-01 | — (humano) | envio | N0 |
| 7 | Envío | DW-18 | `envio-boletin` | fin | N3 |

```mermaid
flowchart LR
  encargo["Encargo<br/><small>HUM-05</small>"]
  perfiles["Perfiles y posición<br/><small>DW-16</small>"]
  analisis["Análisis y wargame<br/><small>DW-11</small>"]
  redaccion["Redacción tipo deep_dive/dd<br/><small>DW-18</small>"]
  procedencia["Verificación<br/><small>DW-23</small>"]
  aprobacion["Aprobación<br/><small>HUM-01</small>"]
  envio["Envío<br/><small>DW-18</small>"]
  encargo --> perfiles
  perfiles --> analisis
  analisis --> redaccion
  redaccion --> procedencia
  procedencia --> aprobacion
  aprobacion --> envio
```

## Notas relacionadas
- [[DW-11-analista-sectorial]]
- [[DW-16-perfilador-competidores]]
- [[DW-18-editor-jefe-boletin]]
- [[DW-23-verificador-procedencia]]
- [[SOP-01-bolet-n-semanal-de-inteligencia]]
- [[SOP-02-alerta-flash]]
- [[SOP-06-resoluci-n-de-predicciones-y-track-record]]
- [[SOP-07-wargaming]]
