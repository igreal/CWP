---
id: KB-ONTOLOGIA
tipo: conocimiento-global
nombre: Ontología de Subacuático.com
version: 1.0.0
estado: borrador
ambito: todos los agentes (obligatorio)
---

# Ontología

Vocabulario y modelo de datos comunes. Un concepto que no esté aquí no existe para la plataforma: se propone su alta a HUM-05.

```mermaid
erDiagram
  CLIENTE ||--o{ PROYECTO : contrata
  PROYECTO ||--o{ PIEZA : contiene
  PIEZA ||--o{ ACTIVO : usa
  PIEZA }o--o{ PUNTO_INMERSION : "trata de"
  PIEZA }o--o{ ESPECIE : "muestra/cita"
  PIEZA }o--o{ CENTRO_BUCEO : menciona
  PIEZA ||--o{ VERIFICACION : pasa
  PIEZA ||--o{ APROBACION : requiere
  PIEZA ||--o{ PUBLICACION : "se publica en"
  ACTIVO ||--o| PROCEDENCIA : "tiene manifest"
  ACTIVO }o--o{ LICENCIA : "sujeto a"
  ACTIVO }o--o{ CONSENTIMIENTO : "sujeto a"
  PUNTO_INMERSION }o--|| DESTINO : "pertenece a"
  PUNTO_INMERSION }o--o{ ESPECIE : "alberga"
  CENTRO_BUCEO }o--o{ PUNTO_INMERSION : opera
  CENTRO_BUCEO }o--|| DESTINO : "ubicado en"
  PUBLICACION }o--|| CANAL : en
```

| Entidad | ID | Atributos clave |
|---|---|---|
| **Pieza** | `PZA-aaaa-nnnnnn` | tipo (KB-TIPOS-PIEZA), línea (media/studio/agency), idiomas, lugar_real, especies, componentes sintéticos, etiqueta, estado, aprobador, fechas |
| **Activo** | `ACT-…` (ID DAM) | tipo (imagen, vídeo, audio, texto, 3D), origen (`real` + autor + licencia / `sintetico` + modelo + versión + workflow + semilla + prompt), estado (candidato, aprobado, marcado, publicado, retirado, cuarentena), especies, lugar, profundidad, manifest |
| **Procedencia** | `C2PA-…` | manifest firmado, marca de agua (id), fecha |
| **Licencia** | `LIC-…` | titular, alcance, territorios, duración, restricciones |
| **Consentimiento** | `CON-…` | persona, uso de imagen/voz, uso sintético sí/no, ámbitos, caducidad, revocado |
| **Punto de inmersión** | `PIN-nnnn` | nombre, destino, coordenadas (internas, nivel de sensibilidad), profundidad mín./máx., tipo, nivel recomendado, acceso, corrientes, temporada, temperatura/visibilidad por mes, protección, permisos, especies, fuentes, fecha de revisión |
| **Especie** | `ESP-nnnn` | AphiaID (WoRMS), nombre científico aceptado, vernáculos por idioma, rasgos diagnósticos, hábitat, rango de profundidad, distribución, estado de conservación, protección legal, sensibilidad (¿ocultar ubicaciones?) |
| **Destino** | `DST-nnnn` | país, región, temporadas, normativa, logística, cámara hiperbárica de referencia |
| **Centro de buceo** | `CEN-nnnn` | datos de contacto, certificadoras, cursos, servicios, puntos, verificado_el, destacado |
| **Cliente** | `CLI-nnnn` | tipo (centro, destino, liveaboard, marca, tienda, editorial, formación), plan, guía de marca, assets, autorizaciones |
| **Proyecto** | `PRY-aaaa-nnn` | cliente, alcance, presupuesto, fechas |
| **Publicación** | `PUB-…` | canal, URL/ID, fecha, etiqueta aplicada, métricas |
| **Canal** | código | web, youtube, instagram, facebook, tiktok, linkedin, newsletter, entrega_cliente |
| **Verificación** | `VER-…` | tipo (factual, especies, seguridad, ambiental, QA visual, marca, cumplimiento, derechos, publicidad), veredicto, hallazgos, agente |

## Estados de la pieza

`idea → brief → investigacion → produccion → qa → verificacion → cumplimiento → aprobacion → localizacion → publicada | entregada → (actualizada) → retirada`

Un **veto** (DW-04 o DW-09) devuelve la pieza a `produccion` con los hallazgos.

## Sensibilidad de datos geográficos

| Nivel | Qué se publica | Ejemplos |
|---|---|---|
| `publico` | Zona y referencia general | Puntos habituales operados por centros |
| `aproximado` | Solo zona amplia | Puntos con fauna sensible |
| `restringido` | Nada de ubicación | Pecios protegidos, yacimientos, refugios de especies amenazadas |

## Notas relacionadas
- [[paquetes/subacuatico/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[DW-02-investigador-documentalista]]
- [[DW-15-gestor-activos]]
- [[SOP-01-pieza-editorial]]
