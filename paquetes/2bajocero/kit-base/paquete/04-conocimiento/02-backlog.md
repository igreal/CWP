---
id: KB-BACKLOG
tipo: conocimiento-global
nombre: Backlog del departamento — estructura, estados y reglas
version: 3.0.0
estado: vigente
ambito: todos los agentes
---

# Backlog del departamento

El backlog vive en la **base de datos de [[MCP-CONTENIDOS]]**. No hay hojas de cálculo: no uses Google Sheets para piezas, calendario, compromisos, métricas, conclusiones ni radar. Es la única fuente de verdad del estado de cada pieza; si no está en el backlog, no existe.

El departamento lo pone CWP en cada llamada: no se pasa como argumento y nunca se ven ni se tocan piezas de otro departamento.

## Código de pieza

Cada pieza tiene un código legible `<PREFIJO>-AAAA-nnnn` (p. ej. `PYM-2026-0007`) que asigna `pieza_crear`: no lo calcules tú. El prefijo es el «Prefijo de piezas» de KB-MARCA. Si `pieza_crear` responde que falta el prefijo, llama una vez a `contenidos_configurar(prefijo=<Prefijo de piezas>)` y repite. Todas las tools de pieza aceptan el código o el id interno; usa siempre el código en mensajes, asuntos y carpetas (`piezas/<código>`).

## Tools

| Para | Tool |
|---|---|
| Ver una pieza (campos, historial y publicaciones) | `pieza_ver(pieza_id=<código>)` |
| Consultar el backlog | `backlog_listar(estado, prioridad, responsable, fecha_desde, fecha_hasta, texto, orden, limite)`; `estado` admite varios separados por comas; `orden`: reciente, prioridad, fecha, actualizacion |
| Salud del backlog | `backlog_resumen(horizonte_dias=14)`: piezas por estado, ideas listas, días cubiertos, huecos del calendario y piezas atascadas > 48 h |
| Dar de alta una idea | `pieza_crear(titulo, formato, estado="idea"|"borrador", prioridad, fecha_prevista, responsable, serie_id, datos_json)` |
| Cambiar campos (sin cambiar estado) | `pieza_actualizar(pieza_id, …, datos_json)`; `datos_json` se fusiona; una clave con `null` se borra |
| Cambiar de estado | `pieza_cambiar_estado(pieza_id, estado, motivo, responsable=<quien la recoge>)` |
| Resultado de la revisión | `pieza_registrar_qa(pieza_id, ok, motivo)` |
| Calendario, compromisos, métricas, conclusiones, radar | `registro_guardar`, `registro_actualizar`, `registro_listar` (ver §Registros) |

«Última actualización» y «Fecha alta» las pone la base de datos; el historial de cambios (quién, cuándo, de qué a qué) queda en la proveniencia de la pieza (`pieza_ver`).

## Campos de la pieza

| Campo editorial | En la base de datos | Quién lo rellena |
|---|---|---|
| ID | `codigo` (automático) | `pieza_crear` |
| Fecha alta / Última actualización | `created_at` / `updated_at` (automáticos) | — |
| Estado | `estado` (y `estado_editorial`, solo lectura) | cada fase, ver §Estados |
| Prioridad | `prioridad`: alta, media, baja | DW-01 / DW-02 |
| Título propuesto | `titulo` (≤ 60 caracteres) | DW-01 (DW-03 lo afina) |
| Tipo de pieza | `formato`: código de KB-TIPOS-PIEZA | DW-01 |
| Serie | `serie_id` (`serie_listar`) | DW-01 |
| Fecha publicación | `fecha_prevista` (AAAA-MM-DD) | DW-02 |
| Responsable actual | `responsable`: DW-nn o HUM-nn | cada fase, siempre al cambiar de estado |
| Tema | `datos.tema` | DW-01 |
| Categoría (pilar de KB-PILARES) | `datos.categoria` | DW-01 |
| Palabra clave principal | `datos.palabra_clave` | DW-01 |
| Intención de búsqueda | `datos.intencion`: informacional, comercial, transaccional, navegacional | DW-01 |
| Afiliación | `datos.afiliacion`: true / false | DW-01 |
| Programas y productos | `datos.programas` (candidatos → definitivo) | DW-01 → DW-08 |
| Fuente / insight | `datos.fuente` (dato y URL) | DW-01 |
| Notas del Director Creativo | `datos.notas` (ángulo, preguntas, qué evitar, caducidad, derivadas) | DW-01 |
| Compromiso de marca | `datos.compromiso` (código `MAR-…`) | DW-02 |
| Hora | `datos.hora` (HH:MM, Madrid) | DW-02 |
| Canales | `datos.canales`: lista de blog, youtube, short, instagram, tiktok, telegram | DW-02 |
| Carpeta | `datos.carpeta`: `piezas/<código>` | DW-03 |
| ID WordPress / URL borrador | `datos.wp_id`, `datos.url_borrador` | DW-03 |
| IDs en plataformas | `datos.ids`: {"youtube", "short", "instagram", "tiktok"} | DW-06 |
| URL publicada | `datos.url_publicada` | DW-06 |
| Observaciones de revisión | `datos.observaciones_revision` (lo guarda `pieza_registrar_qa`) | DW-05 |
| Nº devoluciones | `datos.devoluciones` (suma 1 cada QA KO) | automático |

Ejemplo de alta:

```text
pieza_crear(titulo="Cierra el trimestre en 15 minutos", formato="guia_practica", estado="idea", prioridad="alta",
  responsable="DW-02", datos_json='{"tema": "cierre trimestral", "categoria": "Rutinas", "palabra_clave": "cierre trimestre autonomo",
  "intencion": "informacional", "afiliacion": false, "fuente": "GSC: 1.900 impresiones/mes https://…", "notas": "…"}')
```

## Estados

| Estado editorial | Estado en la BD | Lo pone | Lo recoge |
|---|---|---|---|
| **Borrador** | `borrador` (`pieza_crear(estado="borrador")`) | DW-01 | DW-01 |
| **Pendiente** | `idea` | DW-01 | DW-02 |
| **Planificado** | `guion`: con `fecha_prevista`, hora y canales; en producción | DW-02 | DW-08 / DW-03 / DW-04 |
| **Pendiente de Revisión** | `producida`: artículo, imágenes, vídeo y short terminados | DW-04 (último de la cadena) | DW-05 |
| **En revisión** | `qa` sin resultado | DW-05 al empezar | DW-05 |
| **Devuelto** | `qa` con QA KO (`pieza_registrar_qa(ok=false)`) | DW-05 | DW-03 / DW-04: al corregir, `pieza_cambiar_estado("producida")` |
| **Revisado** | `qa` con QA OK y etiqueta IA (`pieza_marcar_etiqueta_ia`) | DW-05 | DW-06 |
| **Aprobado** | `aprobada` (`pieza_aprobar`, con aprobación de HUM-04) | DW-06 | DW-06 |
| **Programado** | `programada` | DW-06 | DW-06 |
| **Publicado** | `publicada` (y `medida` cuando analítica la cierra) | DW-06 | DW-07 / DW-10 |
| **Descartado** | `descartada` (motivo obligatorio) | DW-01 / HUM-02 | — |

Reglas:
- El estado solo avanza en el orden del circuito: `pieza_cambiar_estado` rechaza los saltos y dice qué estados se permiten. Desde cualquier estado previo a publicada se puede descartar.
- Al cambiar de estado indica siempre `responsable` (quien la recoge ahora).
- Debe haber planificación para **al menos los próximos 10 días** (`backlog_resumen` → `dias_cubiertos`) y una reserva de ≥ 10 ideas Pendiente (`ideas_listas`).
- No se borra nada: lo que no se hace pasa a Descartado con motivo.

## Registros

Lo que en el antiguo backlog eran pestañas son registros del departamento, con `registro_guardar(tipo, datos_json, estado, pieza_id, clave, fecha)`. Con `clave` la llamada es idempotente: si el registro ya existe, se fusionan datos y estado (repetir no duplica). `registro_actualizar(registro_id, estado, datos_json, fecha)` acepta id, código o clave; `registro_listar(tipo, estado, pieza_id, fecha_desde, fecha_hasta)` filtra.

| Tipo | Una entrada por | clave | fecha | estado | datos |
|---|---|---|---|---|---|
| `emision` (calendario) | pieza y canal | `<código>-web|yt|ys|ig|tt|tg` | día de emisión | Planificada, Programada, Retenida modo privado, Publicada, Fallida, Cancelada | canal, formato (artículo, vídeo, short, reel, carrusel, historia), hora, id_externo, url, notas |
| `compromiso` (marcas) | propuesta de marca | — (código `MAR-AAAA-nnnn` automático) | fecha límite | Propuesta, Pendiente aprobación, Aprobado, Rechazado, Entregado, Facturado | fecha_entrada, marca, tipo, descripcion, entregables, canales, importe_eur, divulgacion, aprobado_por, hilo_gmail, piezas |
| `metrica` (histórico diario) | día, pieza y canal | `<AAAA-MM-DD>|<código>|<canal>` | día medido | — | canal, id_externo, url, vistas, usuarios, tiempo_medio_s, ctr_pct, me_gusta, comentarios, compartidos, guardados, seguidores, clics_afiliado, comision_eur, fuente |
| `conclusion` (analítica) | hallazgo | — | día | Nueva, Aplicada, Descartada | hallazgo, evidencia, recomendacion, para |
| `radar` (señales) | señal | URL de la señal | día | Al backlog, Vigilar, Descartar (vacío hasta decidir) | tema, senal (volumen, tendencia, comentarios, hilo viral, novedad de producto, temporada), fuente, url, patron, idea_propia, sensible, potencial_afiliado |

- Solo DW-09 crea compromisos; solo una persona (HUM-05) los aprueba: DW-09 pone «Aprobado» después de su respuesta explícita.
- DW-07 guarda métricas de las piezas publicadas en los últimos 90 días y de las 20 que más ingresan.
- DW-01 marca las conclusiones «Aplicada» cuando las incorpora y decide las señales del radar.

## Notas relacionadas
- [[contenidos]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-02-responsable-planificacion|DW-02-responsable-planificacion]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-MANTENER-BACKLOG|SK-MANTENER-BACKLOG]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/02-backlog|02-backlog]]
