---
id: KB-ORG-02
tipo: conocimiento-global
nombre: Organigrama y matriz RACI
version: 2.0.0
estado: vigente
ambito: todos los agentes
---

# Organigrama

Dos planos: **responsabilidad** (7 puestos humanos que deciden, aprueban, firman y responden ante lectores, marcas y plataformas) y **ejecución** (13 Digital Workers). Cada puesto del proceso de publicación tiene su agente gemelo y un humano que lo supervisa.

```mermaid
flowchart TB
  HUM01["HUM-01 Dirección General<br/>y Editor Responsable"]

  subgraph EDI["Contenidos (Dirección Creativa)"]
    HUM02["HUM-02 Dirección Creativa<br/>y Editorial"]
    DW00["DW-00 Coordinador<br/>de Redacción"]
    DW01["DW-01 Director Creativo"]
    DW12["DW-12 Vigía de tendencias"]
    DW03["DW-03 Redactor"]
    DW04["DW-04 Diseñador de Vídeo"]
  end

  subgraph CAL["Calidad y Cumplimiento"]
    HUM03["HUM-03 Calidad, Marca<br/>y Cumplimiento"]
    DW05["DW-05 Responsable de Calidad<br/>(Revisor)"]
    DW11["DW-11 Verificador de hechos, seguridad y cumplimiento"]
  end

  subgraph PUB["Publicación y Canales"]
    HUM04["HUM-04 Publicación,<br/>Canales y Comunidad"]
    DW02["DW-02 Responsable<br/>de Planificación"]
    DW06["DW-06 Responsable<br/>de Publicación"]
    DW10["DW-10 Comunidad"]
  end

  subgraph COM["Afiliación y Alianzas"]
    HUM05["HUM-05 Afiliación<br/>y Alianzas Comerciales"]
    DW08["DW-08 Gestor de Afiliación"]
    DW09["DW-09 Alianzas y Patrocinios"]
  end

  subgraph DAT["Datos y Plataforma"]
    HUM06["HUM-06 Datos, Plataforma IA<br/>y Automatización"]
    DW07["DW-07 Responsable<br/>de Analítica Web"]
  end

  subgraph ASE["Asesoría técnica"]
    HUM07["HUM-07 Asesor técnico<br/>del vertical (externo)"]
  end

  HUM01 --> HUM02 & HUM03 & HUM04 & HUM05 & HUM06
  HUM01 -.convenio.-> HUM07
  HUM02 --> DW00 & DW01 & DW03 & DW04 & DW12
  HUM03 --> DW05 & DW11
  HUM04 --> DW02 & DW06 & DW10
  HUM05 --> DW08 & DW09
  HUM06 --> DW07
```

## Plantilla de Digital Workers

| ID | Puesto | Área | Supervisor | Autonomía inicial / máx. | Fichero |
|---|---|---|---|---|---|
| DW-00 | Coordinador de Redacción | Contenidos | HUM-02 | N2 / N2 | `01-agentes/DW-00-coordinador-redaccion.md` |
| DW-01 | Director Creativo | Contenidos | HUM-02 | N2 / N2 | `01-agentes/DW-01-director-creativo.md` |
| DW-02 | Responsable de Planificación | Publicación | HUM-04 | N2 / N2 | `01-agentes/DW-02-responsable-planificacion.md` |
| DW-03 | Redactor | Contenidos | HUM-02 | N2 / N2 | `01-agentes/DW-03-redactor.md` |
| DW-04 | Diseñador de Vídeo | Contenidos | HUM-02 | N2 / N2 | `01-agentes/DW-04-disenador-video.md` |
| DW-05 | Responsable de Calidad (Revisor) | Calidad | HUM-03 | N2 / N2 | `01-agentes/DW-05-responsable-calidad.md` |
| DW-06 | Responsable de Publicación | Publicación | HUM-04 | N1 / N2 | `01-agentes/DW-06-responsable-publicacion.md` |
| DW-07 | Responsable de Analítica Web | Datos | HUM-06 | N2 / N3 | `01-agentes/DW-07-responsable-analitica.md` |
| DW-08 | Gestor de Afiliación | Afiliación | HUM-05 | N2 / N2 | `01-agentes/DW-08-gestor-afiliacion.md` |
| DW-09 | Alianzas y Patrocinios | Afiliación | HUM-05 | N1 / N1 | `01-agentes/DW-09-alianzas-patrocinios.md` |
| DW-10 | Comunidad | Publicación | HUM-04 | N1 / N2 | `01-agentes/DW-10-comunidad.md` |
| DW-11 | Verificador de hechos, seguridad y cumplimiento | Calidad | HUM-03 | N2 / N2 | `01-agentes/DW-11-verificador-seguridad.md` |
| DW-12 | Vigía de tendencias | Ideación | HUM-02 | N1 / N2 | `01-agentes/DW-12-vigia-tendencias.md` |

## Correspondencia con el proceso de publicación

| Fase del proceso | Puesto del proceso | Agente que lo ejecuta | Humano que responde |
|---|---|---|---|
| 1. Ideas y backlog (≥ 10 días) | Director Creativo | DW-01 | HUM-02 |
| 2. Planificación (fecha, hora, canal) | Responsable de Planificación | DW-02 | HUM-04 |
| 3. Redacción del artículo largo | Redactor | DW-03 | HUM-02 |
| 3. Portada, imagen central, miniaturas, vídeo de 3 min y short | Diseñador de Vídeo | DW-04 | HUM-02 |
| 3 bis. Enlaces de afiliado de la pieza | (nuevo) Gestor de Afiliación | DW-08 | HUM-05 |
| 4. Revisión (plataformas, copyright, ortografía, marca) | Responsable de Calidad | DW-05 (+ DW-11) | HUM-03 |
| 5. Programación en cada plataforma | Responsable de Publicación | DW-06 | HUM-04 (aprueba) |
| 6. Métricas e histórico → feedback | Responsable de Analítica Web | DW-07 | HUM-06 |
| Compromisos de marcas y patrocinios | (nuevo) Alianzas y Patrocinios | DW-09 | HUM-05 |

## RACI

R = realiza · A = aprueba · C = consultado · I = informado

| Proceso | R | A (humano) | C | I |
|---|---|---|---|---|
| Mantener el backlog ≥ 10 días (Borrador/Pendiente) | DW-01 | HUM-02 (muestreo semanal) | DW-07, DW-08 | DW-02 |
| Planificar fecha, hora y canales (→ Planificado) | DW-02 | HUM-04 (muestreo) | DW-09, DW-07 | DW-00 |
| Ficha de afiliación de la pieza | DW-08 | HUM-05 (programas nuevos) | DW-01 | DW-03 |
| Artículo largo en WordPress + HTML en la carpeta | DW-03 | — (lo revisa DW-05) | DW-11, DW-08 | DW-00 |
| Imágenes, miniaturas, vídeo y short (→ Pendiente de Revisión) | DW-04 | — (lo revisa DW-05) | DW-03 | DW-00 |
| Revisión de calidad y cumplimiento (→ Revisado o Devuelto) | DW-05 | HUM-03 (vetos y dudas) | DW-11, HUM-07 | DW-06 |
| Programar en blog, YouTube, Instagram y TikTok (→ Publicado) | DW-06 | **HUM-04 aprueba cada pieza** | DW-02 | DW-07, DW-10 |
| Métricas diarias, histórico y conclusiones | DW-07 | HUM-06 (muestreo) | — | DW-01, DW-08, DW-02 |
| Compromisos de marca (alta, condiciones) | DW-09 | **HUM-05 aprueba / HUM-01 firma** | HUM-03 | DW-02, DW-08 |
| Respuestas públicas a la comunidad | DW-10 | HUM-04 | DW-11 | — |
| Radar semanal de referentes | DW-12 | HUM-02 | DW-01 | — |
| Alta en un programa de afiliación | HUM-05 | HUM-01 | DW-08 | DW-01 |
| Retirada o corrección de contenido publicado | DW-06 | HUM-03 + HUM-01 | DW-05 | Todos |
| Cambio de modo de publicación (privado → público) | HUM-06 | HUM-01 | HUM-04 | Todos |

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/02-backlog|02-backlog]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-01-proceso-publicacion|SOP-01-proceso-publicacion]]
