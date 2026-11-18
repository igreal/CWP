---
id: KB-ORG-02
tipo: conocimiento-global
nombre: Organigrama y matriz RACI
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Organigrama

Basado en el organigrama real del Área de PBC/FT («ORGANIGRAMA UPBC ACTUAL»): un plano de **responsabilidad humana** (deciden, firman y responden ante el OCI, el Consejo y el SEPBLAC) y un plano de **ejecución** (9 Digital Workers coordinados por DW-00).

```mermaid
flowchart TB
  CEO["CEO Aliseda"]
  HUM09["HUM-09 OCI Aliseda<br/>(órgano de control interno)"]

  subgraph DIR["Dirección del área"]
    HUM01["HUM-01 Director Área PBC/FT Corporativo<br/>Francisco Martín Casares<br/>Representante ante SEPBLAC"]
    HUM02["HUM-02 Responsable PBC/FT Aliseda<br/>Elena Guillén del Real<br/>Autorizada ante SEPBLAC"]
    DW00["DW-00 Coordinador de Operaciones UPBC"]
    DW08["DW-08 Consultas y Comunicación a Negocio"]
  end

  subgraph PROP["Gestión de propuestas"]
    HUM03["HUM-03 Analista Senior · Propuestas"]
    HUM06["HUM-06 Analistas de Propuestas (2)"]
    HUM07["HUM-07 Analistas ADVANT · Propuestas (4)"]
    DW02["DW-02 Admisión y MDD"]
    DW04["DW-04 Análisis de Propuestas"]
  end

  subgraph CTRL["Control interno"]
    HUM04["HUM-04 Analista Senior · Exámenes<br/>y Soporte Control Interno"]
    HUM05["HUM-05 Analista Senior · Controles"]
    DW05["DW-05 Exámenes Especiales"]
    DW07["DW-07 Obligaciones e Informes"]
  end

  subgraph BPO["Operativa BPO"]
    HUM08["HUM-08 BPO · Administración,<br/>Screening, Homologaciones e Incentivos"]
    DW01["DW-01 Recepción y Clasificación"]
    DW03["DW-03 Screening y Alertas"]
    DW06["DW-06 Homologación de Terceros"]
  end

  CEO --> HUM01
  HUM01 -.supervisa.- HUM09
  HUM01 --> HUM02
  HUM02 --> HUM03 & HUM04 & HUM05 & HUM08
  HUM03 --> HUM06 & HUM07
  HUM02 --> DW00 & DW08
  HUM03 --> DW02 & DW04
  HUM04 --> DW05
  HUM05 --> DW07
  HUM08 --> DW01 & DW03 & DW06
```

## Matriz RACI

| Proceso | R (ejecuta) | A (aprueba) | C (consulta) | I (informa) |
|---|---|---|---|---|
| Admisión de cliente / propuesta estándar | DW-02, DW-04 | HUM-03 | DW-03 (screening) | HUM-02 |
| Propuesta riesgo alto o PRP | DW-02, DW-04 | HUM-01 y/o HUM-02 | HUM-03 | OCI |
| Screening y descarte de alertas | DW-03 | HUM-08 | DW-02 | HUM-02 |
| Examen especial y propuesta al OCI | DW-05 | HUM-04 → HUM-02 → OCI | HUM-03 | — |
| Comunicación por indicios al SEPBLAC | — | HUM-01 (Representante) | HUM-04 | OCI |
| Requerimiento SEPBLAC/autoridad | DW-05 (borrador) | HUM-01 | HUM-04 | OCI |
| Homologación terceros / incentivos | DW-06 | HUM-08 | DW-03 | HUM-02 |
| Memoria, autoevaluación, plan de formación | DW-07 | HUM-05 → HUM-02 | DW-04, DW-03 (datos) | OCI, Consejo |
| Consultas de negocio | DW-08 | HUM-02 (si es nueva doctrina) | DW-02, DW-04 | HUM-03 |
| Rechazo de operación / abstención | — | HUM-02 | HUM-04 | OCI |

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/aliseda-pbc/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[paquetes/aliseda-pbc/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[SOP-04-examen-especial]]
