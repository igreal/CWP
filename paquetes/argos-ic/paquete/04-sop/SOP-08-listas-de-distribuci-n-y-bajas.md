---
id: SOP-08
nombre: Listas de distribución y bajas
proceso: SOP-08
estado: oficial
pasos:
- key: altas
  nombre: Altas y cambios de lista (solo personas)
  responsable: HUM-05
  skill: null
  next: []
  autonomia_objetivo: 0
- key: bajas
  nombre: Bajas pedidas por los destinatarios
  responsable: DW-21
  skill: gestion-bajas
  next: []
  autonomia_objetivo: 4
- key: respuestas
  nombre: Respuestas de lectores
  responsable: DW-21
  skill: respuesta-lectores
  next: []
  autonomia_objetivo: 3
---

# SOP-08 · Listas de distribución y bajas

Quién recibe qué.

| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |
|---|---|---|---|---|---|
| 1 | Altas y cambios de lista (solo personas) | HUM-05 | — (humano) | fin | N0 |
| 2 | Bajas pedidas por los destinatarios | DW-21 | `gestion-bajas` | fin | N4 |
| 3 | Respuestas de lectores | DW-21 | `respuesta-lectores` | fin | N3 |

```mermaid
flowchart LR
  altas["Altas y cambios de lista (solo personas)<br/><small>HUM-05</small>"]
  bajas["Bajas pedidas por los destinatarios<br/><small>DW-21</small>"]
  respuestas["Respuestas de lectores<br/><small>DW-21</small>"]

```

## Notas relacionadas
- [[DW-21-atencion-lectores]]
- [[SOP-04-alta-de-cliente-competidor-o-fuente]]
- [[SOP-05-hip-tesis-y-predicciones]]
- [[SOP-07-wargaming]]
- [[SOP-09-cumplimiento-de-fuentes-y-contenidos]]
