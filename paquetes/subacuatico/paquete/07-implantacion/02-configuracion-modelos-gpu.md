---
id: IMP-02
tipo: documentacion-proyecto
nombre: Configuración de modelos y GPU
version: 1.0.0
estado: borrador
---

# Configuración de modelos y GPU

## Restricciones

- Ollama con `OLLAMA_MAX_LOADED_MODELS=1`.
- ComfyUI en el mismo nodo, compartiendo memoria unificada con el modelo de lenguaje.
- Los modelos de vídeo son los más exigentes en memoria y tiempo.

## Decisiones

| Uso | Estrategia |
|---|---|
| Lenguaje (18 DW) | Un único modelo residente con buen *tool calling*; perfiles por temperatura |
| Visión para QA y verificación (DW-16, DW-04) | Si el modelo base es multimodal, usarlo; si no, *workflow* de ComfyUI de análisis (descripción/detección) con salida estructurada |
| Imagen | *Workflows* aprobados en ComfyUI; franja diurna para lotes pequeños |
| Vídeo | Franja nocturna; DW-00 descarga el modelo de lenguaje (`keep_alive: 0`) si hace falta memoria y lo recarga al terminar |
| Voz | Motor TTS local ligero, puede convivir con el LLM |
| Embeddings | Proceso aparte (CPU o instancia separada) |

## Perfiles de agente

| Perfil | Agentes | Temperatura |
|---|---|---|
| Rigor | DW-02, DW-04, DW-09, DW-15, DW-16, DW-00 | 0,0–0,1 |
| Redacción | DW-03, DW-08, DW-13, DW-14, DW-17 | 0,4–0,6 |
| Creativo | DW-05, DW-06, DW-07, DW-01 | 0,7 (ideación) / 0,2 (fichas técnicas) |
| Conversacional | DW-10, DW-12 | 0,4 |
| Análisis | DW-11 | 0,1 |

## Agenda de GPU (DW-00)

| Franja | Prioridad |
|---|---|
| 08:00–20:00 | Conversación (DW-10, DW-13) > previsualizaciones de imagen > QA > resto |
| 20:00–08:00 | Vídeo > variantes masivas > upscaling > doblaje > stock |

Alertas a HUM-05: cola de vídeo que no termina antes de las 07:30; memoria saturada; tiempo de primera respuesta a comunidad > 2 min.

## Catálogo de modelos generativos

Cada modelo/LoRA/workflow: nombre, versión, licencia (uso comercial y sublicencia de salidas), uso permitido, fecha de aprobación, resultado en el juego de regresión. Cualquier cambio vuelve a pasar el juego de regresión y deja los agentes afectados en N1 durante 2 semanas.

## Notas relacionadas
- [[paquetes/subacuatico/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[paquetes/subacuatico/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[DW-00-coordinador-produccion]]
- [[paquetes/subacuatico/paquete/07-implantacion/01-hoja-de-ruta|01-hoja-de-ruta]]
