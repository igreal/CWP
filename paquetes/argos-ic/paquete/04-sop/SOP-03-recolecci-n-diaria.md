---
id: SOP-03
nombre: Recolección diaria
proceso: SOP-03
estado: oficial
pasos:
- key: barridos
  nombre: Barridos programados
  responsable: DW-01…DW-08
  skill: barrido-fuente
  next:
  - calidad
  autonomia_objetivo: 4
- key: calidad
  nombre: Clasificación de errores
  responsable: DW-10
  skill: calidad-fuentes
  next:
  - entidades
  autonomia_objetivo: 3
- key: entidades
  nombre: Resolución de entidades
  responsable: DW-09
  skill: resolucion-entidades
  next: []
  autonomia_objetivo: 3
---

# [[SOP-03]] · Recolección diaria

Barridos deterministas y salud de fuentes.

| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |
|---|---|---|---|---|---|
| 1 | Barridos programados | DW-01…DW-08 | `barrido-fuente` | calidad | N4 |
| 2 | Clasificación de errores | DW-10 | `calidad-fuentes` | entidades | N3 |
| 3 | Resolución de entidades | DW-09 | `resolucion-entidades` | fin | N3 |

```mermaid
flowchart LR
  barridos["Barridos programados<br/><small>DW-01…DW-08</small>"]
  calidad["Clasificación de errores<br/><small>DW-10</small>"]
  entidades["Resolución de entidades<br/><small>DW-09</small>"]
  barridos --> calidad
  calidad --> entidades
```

## Notas relacionadas
- [[DW-01-vigia-web]]
- [[DW-08-vigia-mercado]]
- [[DW-09-resolucion-entidades]]
- [[DW-10-calidad-dato]]
- [[SOP-01-bolet-n-semanal-de-inteligencia]]
- [[SOP-02-alerta-flash]]
- [[SOP-06-resoluci-n-de-predicciones-y-track-record]]
- [[SOP-08-listas-de-distribuci-n-y-bajas]]
