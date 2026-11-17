---
id: SOP-04
nombre: Alta de cliente, competidor o fuente
proceso: SOP-04
estado: oficial
pasos:
- key: peticion
  nombre: Petición del cliente o del analista
  responsable: HUM-05
  skill: null
  next:
  - licitud
  autonomia_objetivo: 0
- key: licitud
  nombre: Revisión de licitud de la fuente
  responsable: DW-22
  skill: revision-cumplimiento
  next:
  - configuracion
  autonomia_objetivo: 2
- key: configuracion
  nombre: Alta en vigilancia.yaml y claves
  responsable: HUM-04
  skill: null
  next:
  - linea_base
  autonomia_objetivo: 0
- key: linea_base
  nombre: Primer barrido (línea base)
  responsable: DW-00
  skill: coordinacion-ciclo-inteligencia
  next: []
  autonomia_objetivo: 3
---

# [[SOP-04]] · Alta de cliente, competidor o fuente

Ampliar el universo vigilado.

| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |
|---|---|---|---|---|---|
| 1 | Petición del cliente o del analista | HUM-05 | — (humano) | licitud | N0 |
| 2 | Revisión de licitud de la fuente | DW-22 | `revision-cumplimiento` | configuracion | N2 |
| 3 | Alta en vigilancia.yaml y claves | HUM-04 | — (humano) | linea_base | N0 |
| 4 | Primer barrido (línea base) | DW-00 | `coordinacion-ciclo-inteligencia` | fin | N3 |

```mermaid
flowchart LR
  peticion["Petición del cliente o del analista<br/><small>HUM-05</small>"]
  licitud["Revisión de licitud de la fuente<br/><small>DW-22</small>"]
  configuracion["Alta en vigilancia.yaml y claves<br/><small>HUM-04</small>"]
  linea_base["Primer barrido (línea base)<br/><small>DW-00</small>"]
  peticion --> licitud
  licitud --> configuracion
  configuracion --> linea_base
```

## Notas relacionadas
- [[DW-00-coordinador-inteligencia]]
- [[DW-22-cumplimiento-fuentes]]
- [[SOP-05-hip-tesis-y-predicciones]]
- [[SOP-07-wargaming]]
- [[SOP-08-listas-de-distribuci-n-y-bajas]]
- [[SOP-09-cumplimiento-de-fuentes-y-contenidos]]
