---
id: KB-ORG-05
tipo: politica-plataforma
nombre: Orquestación y cadena de producción
version: 1.0.0
estado: borrador
ambito: todos los agentes
---

# Orquestación

## 1. Modelo

- **Coordinada** por DW-00 para proyectos de cliente, series editoriales y campañas.
- **Coreografiada** por eventos para la cadena estándar de producción de piezas: cada etapa publica su evento y la siguiente reacciona.

DW-00 enruta, planifica la capacidad de GPU y desbloquea; no produce.

## 2. Objeto de trabajo: la Pieza

```yaml
pieza:
  id: PZA-2026-000431
  tipo: ficha_punto_inmersion          # ver KB-TIPOS-PIEZA
  linea: media                         # media | studio | agency
  cliente_id: null                     # CLI-nnnn si es encargo
  proyecto_id: PRY-2026-012
  idioma_origen: es
  idiomas_destino: [en, fr, de]
  lugar_real: PIN-0042                 # punto de inmersión real al que se refiere (si aplica)
  especies: [ESP-0007, ESP-0112]
  contiene_sintetico: [imagen]          # texto | imagen | video | audio | avatar
  etiqueta_visible_requerida: true      # calculado por DW-09
  estado: en_produccion                 # idea | brief | investigacion | produccion | verificacion | qa | cumplimiento | aprobacion | localizacion | publicada | entregada | retirada
  aprobador: HUM-03
  fechas: {limite_interna: 2026-10-08, publicacion: 2026-10-10}
  artefactos: [ART-…]
  procedencia: [C2PA-…]
```

## 3. Cadena estándar de producción

```mermaid
flowchart LR
  A[Idea / brief<br/>DW-01 · DW-13] --> B[Investigación<br/>DW-02]
  B --> C[Guion / texto<br/>DW-03]
  C --> D[Visual sintético<br/>DW-05 · DW-06]
  D --> E[Audio<br/>DW-07]
  C --> V
  D --> Q[QA visual<br/>DW-16]
  E --> Q
  Q --> V[Verificación científica<br/>y de seguridad · DW-04]
  V --> K[Cumplimiento, derechos<br/>y procedencia · DW-09]
  K --> H{Aprobación<br/>humana}
  H -->|sí| L[Localización<br/>DW-08]
  L --> P[Publicación DW-10<br/>o entrega DW-13]
  P --> M[Medición<br/>DW-11]
  M --> A
  H -->|cambios| C
```

Cada activo aprobado entra al DAM (DW-15) con su procedencia.

## 4. Eventos del bus

| Evento | Publica | Suscriptores | Acción |
|---|---|---|---|
| `brief.aprobado` | DW-01 / DW-13 | DW-00 | Planificar pieza y asignar |
| `investigacion.lista` | DW-02 | DW-03, DW-05 | Dossier con fuentes |
| `texto.borrador` | DW-03 | DW-04, DW-05, DW-06 | Verificar / ilustrar / guionizar |
| `visual.generado` | DW-05 / DW-06 | DW-16 | QA visual |
| `audio.generado` | DW-07 | DW-16 | QA sonoro |
| `qa.superado` | DW-16 | DW-04 | Verificación |
| `verificacion.superada` / `verificacion.veto` | DW-04 | DW-09 / autor | Cumplimiento / corregir |
| `cumplimiento.superado` / `cumplimiento.veto` | DW-09 | CWP (aprobación) / autor | Pedir aprobación / corregir |
| `aprobacion.concedida` | CWP (humano) | DW-08, DW-10, DW-13, DW-15 | Localizar, publicar, entregar, archivar |
| `pieza.publicada` | DW-10 | DW-11, DW-12 | Medir, enlazar |
| `comentario.recibido` | [[MCP-REDES]] / [[MCP-CMS]] | DW-10 | Responder o escalar |
| `reclamacion.recibida` | DW-10 / MCP-EMAIL | DW-09 | Procedimiento de retirada ([[SOP-07]]) |
| `cliente.alta` | DW-13 | DW-00, DW-17, DW-01 | Plan, facturación, estrategia |
| `centro.actualizacion` | DW-12 | DW-02, DW-03 | Actualizar fichas relacionadas |
| `metricas.semanales` | DW-11 | DW-01, DW-00, HUM-04 | Ajustar plan |

## 5. Protocolo de traspaso

Todo traspaso incluye: `pieza_id`, qué se ha hecho, qué se espera y en qué formato, IDs de artefactos, fecha límite interna. El receptor responde `aceptada` o `rechazada + motivo`; sin respuesta en 2 h hábiles, DW-00 reasigna.

## 6. Prioridades

1. **Crítica**: retirada de contenido, error publicado, crisis en redes, entrega de cliente con fecha comprometida en ≤ 24 h.
2. **Alta**: entregables de cliente de la semana, noticias de actualidad con ventana corta.
3. **Normal**: plan editorial.
4. **Baja**: *stock* sintético, reoptimización SEO de piezas antiguas.

## 7. Capacidad de cómputo (GPU)

El nodo ZGX comparte memoria unificada entre **Ollama** (modelo de lenguaje, `OLLAMA_MAX_LOADED_MODELS=1`) y **ComfyUI** (imagen/vídeo). DW-00 gestiona una **agenda de GPU**:

| Franja | Uso prioritario |
|---|---|
| 08:00–20:00 | Modelo de lenguaje residente + generación de imagen ligera (lotes pequeños, previsualizaciones) |
| 20:00–08:00 | Lotes pesados: vídeo, *upscaling*, variantes masivas, doblaje |

Cuando un trabajo de vídeo necesita la memoria, DW-00 pide la descarga temporal del modelo de lenguaje (`keep_alive: 0`) y lo recarga al terminar. Detalle en `07-implantacion/02-configuracion-modelos-gpu.md`.

## Notas relacionadas
- [[paquetes/fincas/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[DW-00-coordinador-produccion]]
- [[SOP-01-pieza-editorial]]
- [[02-configuracion-modelos-gpu]]
