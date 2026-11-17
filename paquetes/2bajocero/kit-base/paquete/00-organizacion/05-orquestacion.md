---
id: KB-ORG-05
tipo: politica-plataforma
nombre: Orquestación, mensajería entre agentes y circuito de una pieza
version: 2.0.0
estado: vigente
ambito: todos los agentes
---

# Orquestación

## 1. Modelo

- **Coreografía por mensajes** (bus de CWP): cada agente, al terminar su fase, actualiza el backlog y deja un mensaje al siguiente (directo) o en un canal. El destinatario se despierta al momento.
- **Tareas programadas** de respaldo: cada agente barre a diario el backlog buscando lo que le toca y no le ha llegado por mensaje (nada se queda parado si un mensaje se pierde o se retiene).
- **Coordinación ligera** de DW-00: no produce; vigila plazos, bloqueos y el estado del flujo, y escala.
- Las personas lo ven todo en **Supervisión → Mensajería** (pueden retener, editar o cancelar mensajes) y reciben en **Mi inbox** las aprobaciones, dudas y avisos.

## 2. Objeto de trabajo: la pieza

Una **pieza** es un tema convertido en un paquete multicanal, identificado por el código del backlog `<PREFIJO>-AAAA-nnnn`:

| Entregable | Fichero en la carpeta de la pieza | Quién |
|---|---|---|
| Ficha de afiliación (productos, enlaces, divulgación) | `ficha-afiliacion.md` | DW-08 |
| Artículo largo (WordPress en borrador + HTML) | `articulo.html` (+ entrada en WordPress) | DW-03 |
| Guion y textos de redes | `guion.md`, `textos-redes.md` | DW-03 |
| Imagen de portada e imagen central | `portada.jpg`, `central.jpg` | DW-04 |
| Miniaturas de YouTube y de Shorts | `miniatura-youtube.jpg`, `miniatura-short.jpg` | DW-04 |
| Vídeo de YouTube (~3 min, resumen sobreimpreso) | `video-youtube.mp4` | DW-04 |
| Short de 30 s (YouTube Shorts, Instagram Reels, TikTok) | `short.mp4` | DW-04 |
| Informe de revisión | `revision.md` | DW-05 |
| Registro de publicaciones, enlaces, IA | `metadatos.json`, `ia.json`, `creditos.json` | conectores |

## 3. Circuito estándar

```mermaid
flowchart LR
  A[DW-01 Director Creativo<br/>Borrador / Pendiente] --> B[DW-02 Planificación<br/>Planificado]
  M[DW-09 Compromisos de marca] -->|canal compromisos-marca<br/>aprobación HUM-05| B
  B -->|con afiliación| C[DW-08 Ficha de afiliación]
  B -->|sin afiliación| D
  C --> D[DW-03 Redactor<br/>artículo + guion]
  D --> E[DW-04 Diseñador de Vídeo<br/>imágenes + vídeo + short<br/>Pendiente de Revisión]
  E -->|canal revision| F[DW-05 Revisor]
  F <-->|pregunta| V[DW-11 Verificador]
  F -->|Devuelto| D
  F -->|Devuelto| E
  F -->|canal publicacion<br/>Revisado| G[DW-06 Publicación]
  G -->|aprobación HUM-04| H[Programado en blog,<br/>YouTube, Instagram, TikTok<br/>Publicado]
  H -->|canal publicado| I[DW-07 Analítica]
  H -->|canal publicado| K[DW-10 Comunidad]
  I -->|canal aprendizajes| A
```

## 4. Eventos del flujo

| Evento | Publica | Suscriptores | Acción |
|---|---|---|---|
| `pieza.pendiente` | DW-01 | DW-02 | Planificar fecha, hora y canales |
| `compromiso.registrado` | DW-09 | DW-02, DW-08, HUM-05 | Incluir en el backlog y preparar enlaces o condiciones |
| `pieza.planificada` | DW-02 | DW-08, DW-03, DW-00 | Ficha de afiliación (si aplica) y redacción |
| `afiliacion.lista` | DW-08 | DW-03 | Redactar con los productos y enlaces |
| `texto.listo` | DW-03 | DW-04 | Producir imágenes, vídeo y short |
| `pieza.para_revision` | DW-04 | DW-05, DW-00 | Revisar la pieza completa |
| `verificacion.solicitada` | DW-05 / DW-03 | DW-11 | Verificar especies, datos técnicos y seguridad |
| `pieza.devuelta` | DW-05 | DW-03, DW-04, DW-00 | Corregir según `revision.md` |
| `pieza.revisada` | DW-05 | DW-06 | Preparar la programación y pedir aprobación |
| `pieza.publicada` | DW-06 | DW-07, DW-10, DW-08 | Seguir métricas, atender comentarios, enlaces |
| `analitica.conclusiones` | DW-07 | DW-01, DW-02, DW-08 | Incorporar a temas, horarios y productos |
| `enlace.roto` | DW-08 | DW-03, DW-00 | Sustituir el enlace en la pieza publicada (con aprobación) |
| `incidencia.produccion` | Cualquier DW | DW-00 | Desbloquear o escalar |

## 5. Protocolo de traspaso (mensajes del bus)

Todo mensaje de traspaso usa `enviar_mensaje` con:
- **asunto**: `<PREFIJO>-AAAA-nnnn · <fase> · <título corto>`
- **tipo**: `instruccion` (le toca trabajar), `pregunta` (necesita respuesta), `aviso` o `evento`.
- **datos** (JSON): `{"pieza": "<código>", "estado_backlog": "…", "ficheros": [...], "fecha_publicacion": "…", "canales": [...], "pendiente": "…"}`
- **mensaje**: qué se ha hecho, qué se espera del destinatario y la fecha límite.

Antes de enviar, el agente actualiza el backlog (estado y responsable, con pieza_cambiar_estado o pieza_actualizar). Sin respuesta ni avance en 24 h, DW-00 reclama y, si sigue parado, escala a la persona supervisora.

## 6. Canales de mensajería

| Canal | Nombre | Suscriptores | Aprobación | Descripción |
|---|---|---|---|---|
| `revision` | Mesa de revisión | DW-05 | No | DW-04 avisa de cada pieza en «Pendiente de Revisión» con su carpeta completa |
| `publicacion` | Mesa de publicación | DW-06 | No | DW-05 deja cada pieza «Revisado» lista para programar |
| `publicado` | Piezas publicadas | DW-07, DW-10 | No | DW-06 anuncia lo programado/publicado con sus URLs e ids |
| `aprendizajes` | Aprendizajes de analítica | DW-01, DW-02, DW-08 | No | Conclusiones de DW-07: qué temas, formatos, horarios y productos funcionan |
| `compromisos-marca` | Compromisos de marca | DW-02, DW-08 | Sí | DW-09 registra compromisos con marcas; HUM-05 los aprueba antes de que lleguen a planificación |
| `alertas-afiliacion` | Alertas de afiliación | DW-03, DW-01, DW-08 | No | Enlaces rotos, productos agotados o descatalogados, programas nuevos |
| `incidencias` | Incidencias de producción | DW-00 | No | Bloqueos, fallos de conectores, coste anómalo |

Los traspasos 1-a-1 del circuito (DW-02 → DW-08 → DW-03 → DW-04, devoluciones de DW-05, consultas a DW-11) son **mensajes directos**.

## 7. Prioridades

1. **Urgente (E3)**: retirada o corrección de algo publicado (error de seguridad, divulgación omitida, reclamación), aviso de una plataforma.
2. **Alta**: piezas con compromiso de marca y fecha cerrada; piezas que se publican en ≤ 48 h; enlaces rotos en las 20 piezas que más ingresan.
3. **Normal**: flujo diario del backlog.
4. **Baja**: actualizaciones de piezas antiguas, mejoras del catálogo.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-TRASPASO-BUS|SK-TRASPASO-BUS]]
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/02-backlog|02-backlog]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-01-proceso-publicacion|SOP-01-proceso-publicacion]]
