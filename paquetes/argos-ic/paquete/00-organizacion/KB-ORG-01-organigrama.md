# KB-ORG-01 · Organigrama de Argos

```mermaid
flowchart TB
  UDIR["Dirección de inteligencia<br/><small>Director/a de Inteligencia</small>"]
  UREC["Recolección<br/><small>Ingeniero/a de datos y fuentes</small>"]
  UGRA["Grafo y calidad del dato<br/><small>Ingeniero/a de datos y fuentes</small>"]
  UANA["Análisis<br/><small>Analista sénior de sector</small>"]
  USIM["Simulación y estrategia<br/><small>Estratega (simulación)</small>"]
  UENT["Entrega y difusión<br/><small>Director/a de Inteligencia</small>"]
  UCUM["Cumplimiento y procedencia<br/><small>Jurista (externo, parcial)</small>"]
  UDIR --> UREC
  UDIR --> UGRA
  UDIR --> UANA
  UDIR --> USIM
  UDIR --> UENT
  UDIR --> UCUM
```

## Unidades

| Unidad | Nombre | Responsable | Color | Digital workers |
|---|---|---|---|---|
| U-DIR | Dirección de inteligencia | HUM-01 | `#1f3a5f` | DW-00 |
| U-REC | Recolección | HUM-04 | `#0e7490` | DW-01, DW-02, DW-03, DW-04, DW-05, DW-06, DW-07, DW-08 |
| U-GRA | Grafo y calidad del dato | HUM-04 | `#4d7c0f` | DW-09, DW-10 |
| U-ANA | Análisis | HUM-02 | `#7c3aed` | DW-11, DW-12, DW-13, DW-14, DW-15 |
| U-SIM | Simulación y estrategia | HUM-03 | `#b45309` | DW-16, DW-17 |
| U-ENT | Entrega y difusión | HUM-01 | `#be123c` | DW-18, DW-19, DW-20, DW-21 |
| U-CUM | Cumplimiento y procedencia | HUM-06 | `#475569` | DW-22, DW-23 |

## Notas relacionadas
- [[KB-ORG-03-mapa-agentes]]
- [[KB-ORG-04-mcp-tools]]
- [[KB-ORG-05-canales]]
- [[paquetes/argos-ic/paquete/07-implantacion/01-hoja-de-ruta|01-hoja-de-ruta]]
