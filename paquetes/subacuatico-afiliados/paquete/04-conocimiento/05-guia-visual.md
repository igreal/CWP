---
id: KB-GUIA-VISUAL
tipo: conocimiento-global
nombre: Guía visual — imágenes, miniaturas y vídeo
version: 2.0.0
estado: vigente
responsable: HUM-02
ambito: DW-04, DW-05, DW-06
---

# Guía visual

## Real o sintético

| Caso | Fuente de la imagen | Rótulo |
|---|---|---|
| Lugar concreto (un punto de inmersión, un arrecife, un barco) | **Real**: Pexels, colaboradores con cesión o vídeo de la marca con licencia | Crédito |
| Especie en su hábitat | Real preferente; si sintética, sin ubicarla en un lugar concreto | Crédito / «Imagen generada con IA» |
| Concepto (flotabilidad, equipo genérico, ilustración técnica, ambiente) | Sintética (Gemini) o real | «Imagen generada con IA» si es fotorrealista |
| Producto de marca | Solo fotos oficiales permitidas por el programa o fotografía propia; **nunca IA** | Crédito de la marca |
| Personas reconocibles | Solo con consentimiento; nunca generadas a semejanza de alguien real | — |

## Paleta y estilo

- Azul profundo de marca `#0a4f70`, turquesa, blancos limpios; acento amarillo `#f2b705` para etiquetas.
- Fotografía natural: luz que se pierde con la profundidad, partículas en suspensión, colores realistas. Nada de saturación irreal ni fauna imposible.
- Buceadores siempre con buena flotabilidad y trim horizontal, equipo completo, manos fuera del arrecife.

## Entregables de imagen (DW-04)

| Fichero | Formato `media_componer_imagen` | Contenido |
|---|---|---|
| `portada.jpg` | `blog` (1200×675) | Imagen principal del tema, sin texto o con título corto |
| `central.jpg` | `central` (1600×900) | Imagen de apoyo en mitad del artículo (comparativa visual, infografía sencilla, escena) |
| `miniatura-youtube.jpg` | `youtube` (1280×720) | Desde la portada: título de 3-6 palabras en mayúsculas, alto contraste, 1 elemento protagonista, etiqueta opcional («TOP 5», «GUÍA 2026») |
| `miniatura-short.jpg` | `short` (1080×1920) | Desde la portada: título de 2-4 palabras en la zona central segura |

Las miniaturas no prometen lo que el vídeo no da, no usan logotipos de marcas ni caras de sorpresa artificiales.

## Prompts de imagen (Gemini)

En inglés, concretos y en este orden: sujeto (especie con nombre científico) → acción → entorno (tipo de arrecife, profundidad aproximada, luz) → encuadre y óptica («wide-angle underwater photo, 16mm, natural light») → estilo («editorial nature photography»). El conector añade las reglas de buceo responsable. Máximo 6 imágenes por pieza; si una sale mal, se ajusta el prompt (no se insiste más de 2 veces).

## Vídeo de YouTube (~3 min) — `video-youtube.mp4`

- 16:9, 1920×1080. 12-20 escenas de 8-14 s.
- Escena 1: título (texto grande centrado) sobre la portada. Escenas 2-…: una idea del resumen del artículo por escena, texto sobreimpreso ≤ 12 palabras, abajo.
- Visuales: imágenes de la pieza (portada, central, otras generadas), 1-3 clips de Veo (16:9, 8 s) o vídeos de Pexels.
- Locución sintética (380-450 palabras) y música suave con licencia (`musica/`) a volumen bajo.
- Rótulo permanente «Imágenes generadas con IA» si hay material sintético realista.
- Última escena: llamada a la acción («Guía completa y enlaces en la descripción») sobre color de marca.

## Short (30 s) — `short.mp4`

- 9:16, 1080×1920. 4-6 escenas de 4-8 s. Gancho en la primera escena (texto ≤ 6 palabras).
- 3 ideas básicas del artículo; cierre «Guía completa: enlace en la bio».
- Locución de 60-75 palabras o solo música; textos grandes en la zona central (evitar el 15 % inferior y superior, donde la plataforma pone botones).
- El mismo `short.mp4` sirve para YouTube Shorts, Instagram Reels y TikTok.

## Control de calidad visual (DW-04 antes de entregar, DW-05 en revisión)

Manos y aletas bien formadas; reguladores en la boca; sin texto basura ni marcas de agua en imágenes generadas; especies reconocibles y correctas; colores plausibles; legibilidad del texto en móvil; duración dentro de rango; audio sin cortes.

## Notas relacionadas
- [[paquetes/2bajocero/conocimiento_departamentos/buceo/conocimiento/05-guia-visual|05-guia-visual]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-04-disenador-video|DW-04-disenador-video]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-04-disenador-video|DW-04-disenador-video]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-IMAGENES-PIEZA|SK-IMAGENES-PIEZA]]
- [[04-guia-visual-sintetica]]
