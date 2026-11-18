---
id: SOP-02
nombre: Alerta flash
proceso: SOP-02
estado: oficial
pasos:
- key: deteccion
  nombre: Detección de señal crítica
  responsable: DW-01…DW-08
  skill: triaje-senales
  next:
  - evaluacion
  autonomia_objetivo: 4
- key: evaluacion
  nombre: Evaluación y redacción
  responsable: DW-19
  skill: alerta-flash
  next:
  - procedencia
  autonomia_objetivo: 3
- key: procedencia
  nombre: Verificación exprés
  responsable: DW-23
  skill: verificacion-procedencia
  next:
  - aprobacion
  autonomia_objetivo: 3
- key: aprobacion
  nombre: Aprobación urgente
  responsable: HUM-01
  skill: null
  next:
  - envio
  autonomia_objetivo: 0
- key: envio
  nombre: Envío a la lista de alertas
  responsable: DW-19
  skill: envio-boletin
  next: []
  autonomia_objetivo: 3
---

# [[SOP-02]] · Alerta flash

Movimiento crítico que no puede esperar al boletín.

| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |
|---|---|---|---|---|---|
| 1 | Detección de señal crítica | DW-01…DW-08 | `triaje-senales` | evaluacion | N4 |
| 2 | Evaluación y redacción | DW-19 | `alerta-flash` | procedencia | N3 |
| 3 | Verificación exprés | DW-23 | `verificacion-procedencia` | aprobacion | N3 |
| 4 | Aprobación urgente | HUM-01 | — (humano) | envio | N0 |
| 5 | Envío a la lista de alertas | DW-19 | `envio-boletin` | fin | N3 |

```mermaid
flowchart LR
  deteccion["Detección de señal crítica<br/><small>DW-01…DW-08</small>"]
  evaluacion["Evaluación y redacción<br/><small>DW-19</small>"]
  procedencia["Verificación exprés<br/><small>DW-23</small>"]
  aprobacion["Aprobación urgente<br/><small>HUM-01</small>"]
  envio["Envío a la lista de alertas<br/><small>DW-19</small>"]
  deteccion --> evaluacion
  evaluacion --> procedencia
  procedencia --> aprobacion
  aprobacion --> envio
```

## Notas relacionadas
- [[DW-01-vigia-web]]
- [[DW-08-vigia-mercado]]
- [[DW-19-alertas-flash]]
- [[DW-23-verificador-procedencia]]
- [[SOP-01-bolet-n-semanal-de-inteligencia]]
- [[SOP-06-resoluci-n-de-predicciones-y-track-record]]
- [[SOP-08-listas-de-distribuci-n-y-bajas]]
- [[SOP-10-informe-trimestral-y-due-diligence-comercial]]
