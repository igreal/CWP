---
id: KB-ORG-02
tipo: conocimiento-global
nombre: Organigrama y matriz RACI
version: 1.0.0
estado: borrador
ambito: todos los agentes
---

# Organigrama

Dos planos que conviven: **responsabilidad** (6 roles humanos que deciden, firman y responden) y **ejecución** (18 Digital Workers organizados en cinco áreas, coordinados operativamente por DW-00).

```mermaid
flowchart TB
  HUM01["HUM-01 Dirección General<br/>y Comercial"]

  subgraph PLAT["Plataforma y cumplimiento"]
    HUM05["HUM-05 Resp. Plataforma IA<br/>y Cumplimiento"]
    DW00["DW-00 Coordinador<br/>de Producción"]
    DW09["DW-09 Cumplimiento,<br/>Procedencia y Derechos"]
  end

  subgraph ED["Editorial"]
    HUM03["HUM-03 Dirección Editorial"]
    DW01["DW-01 Estratega<br/>de Contenidos y SEO"]
    DW02["DW-02 Investigador<br/>Documentalista"]
    DW03["DW-03 Redactor Editorial"]
    DW08["DW-08 Localización"]
    DW10["DW-10 Publicación<br/>y Comunidad"]
  end

  subgraph CI["Ciencia y seguridad"]
    HUM06["HUM-06 Panel Científico-Técnico<br/>(biología marina + instrucción)"]
    DW04["DW-04 Verificador Científico<br/>y de Seguridad"]
  end

  subgraph STU["Studio sintético"]
    HUM02["HUM-02 Dirección Creativa"]
    DW05["DW-05 Director de Arte<br/>Sintético"]
    DW06["DW-06 Productor de Vídeo<br/>y Animación"]
    DW07["DW-07 Voz y Audio"]
    DW15["DW-15 Gestor de Activos"]
    DW16["DW-16 Control de Calidad<br/>Visual"]
  end

  subgraph NEG["Negocio"]
    HUM04["HUM-04 Resp. Cuentas<br/>y Crecimiento"]
    DW11["DW-11 Rendimiento<br/>y Paid Media"]
    DW12["DW-12 Directorio<br/>de Centros"]
    DW13["DW-13 Ejecutivo de Cuentas"]
    DW14["DW-14 Comercial<br/>y Partnerships"]
    DW17["DW-17 Administración<br/>y Facturación"]
  end

  HUM01 --> HUM02 & HUM03 & HUM04 & HUM05
  HUM01 -.convenio.-> HUM06
  HUM01 --> DW14 & DW17
  HUM05 --> DW00 & DW09
  HUM03 --> DW01 & DW02 & DW03 & DW08 & DW10
  HUM06 --> DW04
  HUM02 --> DW05 & DW06 & DW07 & DW15 & DW16
  HUM04 --> DW11 & DW12 & DW13
```

> DW-04 (verificación) y DW-09 (cumplimiento) no dependen de quien produce: tienen **derecho de veto** sobre cualquier pieza y solo un humano de nivel superior puede levantarlo con justificación registrada.

## Plantilla de Digital Workers

| ID | Nombre | Área | Supervisor | Autonomía máx. | Fichero |
|---|---|---|---|---|---|
| DW-00 | Coordinador de Producción | Plataforma | HUM-05 | N2 | `01-agentes/DW-00-coordinador-produccion.md` |
| DW-01 | Estratega de Contenidos y SEO | Editorial | HUM-03 | N2 | `01-agentes/DW-01-estratega-contenidos-seo.md` |
| DW-02 | Investigador Documentalista | Editorial | HUM-03 | N3 | `01-agentes/DW-02-investigador-documentalista.md` |
| DW-03 | Redactor Editorial | Editorial | HUM-03 | N1 | `01-agentes/DW-03-redactor-editorial.md` |
| DW-04 | Verificador Científico y de Seguridad | Ciencia | HUM-06 | N2 | `01-agentes/DW-04-verificador-cientifico-seguridad.md` |
| DW-05 | Director de Arte Sintético | Studio | HUM-02 | N2 | `01-agentes/DW-05-director-arte-sintetico.md` |
| DW-06 | Productor de Vídeo y Animación | Studio | HUM-02 | N1 | `01-agentes/DW-06-productor-video-animacion.md` |
| DW-07 | Voz y Audio | Studio | HUM-02 | N2 | `01-agentes/DW-07-voz-audio.md` |
| DW-08 | Localización | Editorial | HUM-03 | N2 | `01-agentes/DW-08-localizacion.md` |
| DW-09 | Cumplimiento, Procedencia y Derechos | Plataforma | HUM-05 | N2 | `01-agentes/DW-09-cumplimiento-procedencia-derechos.md` |
| DW-10 | Publicación y Comunidad | Editorial | HUM-03 | N2 | `01-agentes/DW-10-publicacion-comunidad.md` |
| DW-11 | Rendimiento y Paid Media | Negocio | HUM-04 | N1 | `01-agentes/DW-11-rendimiento-paid-media.md` |
| DW-12 | Directorio de Centros | Negocio | HUM-04 | N2 | `01-agentes/DW-12-directorio-centros.md` |
| DW-13 | Ejecutivo de Cuentas | Negocio | HUM-04 | N1 | `01-agentes/DW-13-ejecutivo-cuentas.md` |
| DW-14 | Comercial y Partnerships | Negocio | HUM-01 | N1 | `01-agentes/DW-14-comercial-partnerships.md` |
| DW-15 | Gestor de Activos | Studio | HUM-02 | N3 | `01-agentes/DW-15-gestor-activos.md` |
| DW-16 | Control de Calidad Visual | Studio | HUM-02 | N2 | `01-agentes/DW-16-control-calidad-visual.md` |
| DW-17 | Administración y Facturación | Negocio | HUM-01 | N2 | `01-agentes/DW-17-administracion-facturacion.md` |

## RACI de procesos clave

R = realiza · A = aprueba · C = consultado · I = informado

| Proceso | R | Revisión | A (humano) | C | I |
|---|---|---|---|---|---|
| Plan editorial del medio | DW-01 | — | HUM-03 | DW-11, DW-02 | DW-00 |
| Artículo / ficha de punto o especie | DW-02 → DW-03 | DW-04, DW-09 | HUM-03 | DW-05, DW-08 | DW-10 |
| Imagen o ilustración sintética | DW-05 | DW-16, DW-04, DW-09 | HUM-02 (HUM-06 si técnica/científica) | DW-15 | Cliente |
| Vídeo / animación | DW-06 (+ DW-07) | DW-16, DW-04, DW-09 | HUM-02 | DW-03, DW-08 | Cliente |
| Publicación en medio y redes | DW-10 | DW-09 | HUM-03 (N1) / muestreo (N2) | DW-11 | — |
| Campaña de pago | DW-11 | DW-09 | HUM-04 (presupuesto) | DW-13 | Cliente |
| Onboarding de cliente de agencia | DW-13 | — | HUM-04 | DW-14, DW-17 | DW-00 |
| Entrega a cliente | DW-13 | DW-16, DW-09 | HUM-02 / HUM-03 según pieza | DW-15 | HUM-04 |
| Alta/actualización de centro en directorio | DW-12 | DW-09 | Muestreo HUM-04 | DW-02 | Centro |
| Licencia de *stock* sintético | DW-15 | DW-09 | HUM-02 | DW-17 | — |
| Retirada de contenido (reclamación) | DW-09 | — | HUM-05 (+ HUM-01) | DW-10 | Reclamante |
| Presupuestos y facturas | DW-17 | — | HUM-01 | DW-13, DW-14 | — |

## Notas relacionadas
- [[paquetes/fincas/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-CWP-CORE|MCP-CWP-CORE]]
- [[MCP-DAM]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
