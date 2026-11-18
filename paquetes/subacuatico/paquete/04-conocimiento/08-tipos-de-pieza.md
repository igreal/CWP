---
id: KB-TIPOS-PIEZA
tipo: catalogo
nombre: Catálogo de tipos de pieza y cadena obligatoria
version: 1.0.0
estado: borrador
ambito: DW-00 (planificación) y todos los agentes
---

# Tipos de pieza

Leyenda de etapas: **INV** investigación (DW-02) · **RED** redacción (DW-03) · **VIS** visual (DW-05/06) · **AUD** audio (DW-07) · **QA** (DW-16) · **VER** verificación (DW-04) · **EXP** experto HUM-06 · **CUM** cumplimiento (DW-09) · **LOC** localización (DW-08).

| Tipo | Línea | Cadena obligatoria | Aprobación | Autonomía máx. publicación | Etiqueta visible por defecto |
|---|---|---|---|---|---|
| `articulo` | Media | INV · RED · VER · CUM | HUM-03 | N1 | No (revisión editorial documentada); ilustraciones sintéticas con pie |
| `noticia` | Media | INV · RED · VER · CUM | HUM-03 | N1 | No (revisión editorial) |
| `ficha_punto_inmersion` | Media | INV · RED · VIS · QA · VER · CUM | HUM-03 | N1 | Sí en imágenes sintéticas del lugar |
| `ficha_especie` | Media | INV · RED · VIS · QA · VER · EXP (ilustración) · CUM | HUM-03 | N1 | Pie "Ilustración generada con IA y validada por…" |
| `guia_destino` | Media | INV · RED · VIS · QA · VER · CUM | HUM-03 | N1 | Sí en imágenes sintéticas del lugar |
| `video_youtube` | Media/Agency | INV · RED · VIS · AUD · QA · VER · CUM | HUM-02 + HUM-03 | N1 | Sí si hay planos fotorrealistas sintéticos o voz sintética realista; etiqueta nativa de plataforma |
| `reel_short` | Media/Agency | RED · VIS · AUD · QA · VER · CUM | HUM-03 (N1) → plantilla aprobada (N2) | N2 | Igual que vídeo |
| `post_redes` | Media/Agency | RED · (VIS · QA) · CUM | Plantilla aprobada | N2 | Según componentes |
| `newsletter` | Media | RED · CUM | HUM-03 | N1 | No |
| `imagen_sintetica` | Studio | VIS · QA · VER · CUM | HUM-02 | N1 | Sí si fotorrealista y puede confundirse con real |
| `ilustracion_cientifica` | Studio | INV · VIS · QA · VER · EXP · CUM | HUM-02 + HUM-06 | N1 | Crédito "ilustración generada con IA, validación científica" |
| `ilustracion_tecnica` | Studio | INV · VIS · QA · VER · EXP · CUM | HUM-02 + HUM-06 | N1 | Crédito equivalente |
| `animacion_formativa` | Studio | INV · RED · VIS · AUD · QA · VER · EXP · CUM | HUM-02 + HUM-06 | N1 | Crédito + aviso "no sustituye a un curso" |
| `producto_en_escena` | Studio | VIS · QA · VER · CUM + revisión de la marca | HUM-02 + cliente | N1 | Sí |
| `avatar_marca` | Studio | VIS · QA · CUM (+ consentimiento si procede) | HUM-02 + HUM-05 | N1 | Sí cuando hable o aparezca como persona |
| `locucion` | Studio | AUD · QA · CUM | HUM-02 | N2 | Crédito de voz sintética |
| `campana_pago` | Agency | VIS/RED · QA · VER · CUM | HUM-04 (+ cliente) | N1 | Según componentes + políticas de la plataforma |
| `ficha_centro` | Media | INV · CUM | Muestreo HUM-04 | N2 | No |
| `stock_coleccion` | Studio | VIS · QA · VER · CUM | HUM-02 | N1 | Metadatos + licencia obliga a etiquetar |
| `entrega_cliente` | Agency/Studio | Según tipos incluidos | HUM-02 / HUM-03 + HUM-04 | N1 | Según componentes; se informa al cliente |

**LOC** se añade a cualquier tipo con `idiomas_destino` después de la aprobación del original; la traducción de texto de interés público sin revisión humana requiere etiqueta.

## Notas relacionadas
- [[08-tipos-de-expediente]]
- [[paquetes/subacuatico/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[DW-00-coordinador-produccion]]
- [[SK-EVALUAR-TRANSPARENCIA-IA]]
- [[paquetes/subacuatico/paquete/06-plantillas/plantillas|plantillas]]
