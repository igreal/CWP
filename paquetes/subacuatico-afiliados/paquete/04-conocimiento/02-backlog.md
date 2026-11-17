---
id: KB-BACKLOG
tipo: conocimiento-global
nombre: BacklogSubacuatico — estructura, estados y reglas
version: 2.0.0
estado: vigente
ambito: todos los agentes
---

# BacklogSubacuatico

Hoja de Google Sheets **BacklogSubacuatico** (alias `backlog` en MCP-SHEETS: `hoja="backlog"`). Es la única fuente de verdad del estado de cada pieza. La crea o completa `./cwp-mac.sh subacuatico-preparar` (no borra columnas existentes; añade las que falten).

## Pestaña «Backlog» (una fila por pieza)

| Columna | Quién la rellena | Contenido |
|---|---|---|
| ID | DW-01 | `SUB-AAAA-nnnn`, correlativo por año: consulta la pestaña, toma el mayor número del año y suma 1 |
| Fecha alta | DW-01 | AAAA-MM-DD |
| Estado | cada fase | Ver §Estados (lista validada) |
| Prioridad | DW-01 / DW-02 | Alta, Media, Baja |
| Tema | DW-01 | Tema en una línea |
| Título propuesto | DW-01 (DW-03 lo afina) | Título SEO (≤ 60 caracteres) |
| Tipo de pieza | DW-01 | Código de `KB-TIPOS-PIEZA` (comparativa, guia_compra, guia_destino…) |
| Categoría | DW-01 | Pilar de `KB-PILARES` (Equipo, Destinos, Cruceros, Vida marina, Formación, Técnica y seguridad, Fotografía, Conservación) |
| Palabra clave principal | DW-01 | Búsqueda objetivo |
| Intención de búsqueda | DW-01 | informacional, comercial, transaccional, navegacional |
| Afiliación | DW-01 | Sí / No |
| Programas y productos | DW-01 (idea) → DW-08 (definitivo) | p. ej. «amazon_es, awin_tradeinn · ordenadores de iniciación» |
| Compromiso de marca | DW-02 | ID de la pestaña Compromisos (`MAR-AAAA-nnn`) o vacío |
| Fuente / insight | DW-01 | De dónde sale la idea: Search Console, competencia, Reddit, analítica (con URL o dato) |
| Notas del Director Creativo | DW-01 | Enfoque, ángulo diferencial, qué debe responder la pieza, qué evitar |
| Fecha publicación | DW-02 | AAAA-MM-DD del artículo (las demás emisiones en la pestaña Calendario) |
| Hora | DW-02 | HH:MM (hora de Madrid) |
| Canales | DW-02 | blog, youtube, short, instagram, tiktok (separados por comas) |
| Responsable actual | cada fase | DW-nn o HUM-nn que tiene la pieza ahora |
| Carpeta | DW-03 | `piezas/SUB-AAAA-nnnn` |
| ID WordPress / URL borrador | DW-03 | Id de la entrada y enlace de vista previa |
| ID YouTube / ID Short / ID Instagram / ID TikTok | DW-06 | Id del vídeo o id de la cola |
| Observaciones de revisión | DW-05 | Resumen de la última revisión (detalle en `revision.md`) |
| Nº devoluciones | DW-05 | Contador |
| URL publicada | DW-06 | URL final del artículo |
| Última actualización | todos | Fecha y hora (`{{ahora}}`) |

## Estados

| Estado | Significado | Lo pone | Lo recoge |
|---|---|---|---|
| **Borrador** | Idea que necesita más información o maduración | DW-01 | DW-01 |
| **Pendiente** | Idea lista para planificar | DW-01 | DW-02 |
| **Planificado** | Con fecha, hora y canales; en producción | DW-02 | DW-08 / DW-03 / DW-04 |
| **Pendiente de Revisión** | Artículo, imágenes, vídeo y short terminados | DW-04 (último de la cadena de redacción) | DW-05 |
| **Devuelto** | La revisión pide cambios (ver Observaciones y `revision.md`) | DW-05 | DW-03 / DW-04 |
| **Revisado** | Aprobado en calidad, listo para programar | DW-05 | DW-06 |
| **Publicado** | Programado o publicado en todas sus plataformas | DW-06 | DW-07 / DW-10 |
| **Descartado** | No se hará (motivo en Notas) | DW-01 / HUM-02 | — |

Reglas:
- El estado solo avanza en el orden del circuito; nadie salta fases. Una pieza «Devuelto» vuelve a «Pendiente de Revisión» cuando se corrige.
- Al cambiar de estado se actualizan siempre «Responsable actual» y «Última actualización».
- Debe haber planificación para **al menos los próximos 10 días** (filas Planificado con fecha) y una reserva de ≥ 10 ideas Pendiente.
- No se borran filas: lo que no se hace pasa a Descartado.

## Pestaña «Calendario» (una fila por emisión)

`ID emisión` (`<ID pieza>-<canal>`, p. ej. `SUB-2026-0007-yt`), `ID pieza`, `Canal` (blog, youtube, short, instagram, tiktok), `Formato` (artículo, vídeo, short, reel, carrusel, historia), `Fecha`, `Hora`, `Estado` (Planificada, Programada, Retenida modo privado, Publicada, Fallida, Cancelada), `ID externo / cola`, `URL`, `Notas`. La crea DW-02 al planificar y la actualiza DW-06 al programar.

## Pestaña «Compromisos»

`ID` (`MAR-AAAA-nnn`), `Fecha entrada`, `Marca`, `Tipo` (contenido patrocinado, colaboración, mención, afiliación premium, cesión de producto), `Descripción`, `Entregables`, `Canales`, `Fecha límite`, `Importe (€)`, `Divulgación exigida`, `Estado` (Propuesta, Pendiente aprobación, Aprobado, Rechazado, Entregado, Facturado), `Aprobado por`, `Hilo Gmail`, `Piezas`. Solo DW-09 añade filas; solo una persona (HUM-05) pone «Aprobado».

## Pestaña «Métricas» (histórico diario)

`Fecha`, `ID pieza`, `Canal`, `ID externo`, `URL`, `Vistas`, `Usuarios`, `Tiempo medio (s)`, `CTR %`, `Me gusta`, `Comentarios`, `Compartidos`, `Guardados`, `Seguidores`, `Clics afiliado`, `Comisión (€)`, `Fuente`. DW-07 añade una fila por pieza y canal con datos del día (acumulados a fecha), para las piezas publicadas en los últimos 90 días y las 20 que más ingresan.

## Pestaña «Conclusiones»

`Fecha`, `Hallazgo`, `Evidencia`, `Recomendación`, `Para` (DW-01, DW-02, DW-08, HUM-xx), `Estado` (Nueva, Aplicada, Descartada). DW-07 las escribe; DW-01 marca Aplicada cuando las incorpora.

## Pestaña «Radar»

`Fecha`, `Tema`, `Señal` (volumen, tendencia, hilo viral, novedad de producto, temporada), `Fuente`, `URL`, `Potencial afiliado`, `Decisión` (Al backlog, Vigilar, Descartar). Bloc de notas de DW-01.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/04-conocimiento/02-backlog|02-backlog]]
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-02-responsable-planificacion|DW-02-responsable-planificacion]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-01-proceso-publicacion|SOP-01-proceso-publicacion]]
