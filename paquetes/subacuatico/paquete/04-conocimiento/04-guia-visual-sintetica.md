---
id: KB-GUIA-VISUAL
tipo: conocimiento-global
nombre: Guía visual y de generación sintética
version: 1.0.0
estado: borrador
responsable: HUM-02
ambito: DW-05, DW-06, DW-16, DW-04, DW-15
---

# Guía visual y de generación sintética

## 1. Estética de la casa

- **Naturalismo luminoso**: imágenes que parecen tomadas por un gran fotógrafo submarino en un buen día, no fantasías.
- Composición con aire, sujeto claro, fondo de agua azul limpio (*negative space*) cuando es posible.
- Color fiel a la profundidad: se permite la "corrección de color" que haría un fotógrafo con flash/filtro, no colores imposibles.
- Personas: buceadores diversos, equipados con corrección, sin protagonismo excesivo sobre la vida marina.

## 2. Física del agua (lo que hace creíble una escena)

| Elemento | Regla |
|---|---|
| Absorción de color | Con luz natural, el rojo desaparece en los primeros metros, luego naranja y amarillo; a 20–30 m domina el azul-verde. Colores cálidos intensos solo con fuente de luz artificial cercana |
| Luz solar | Rayos (*god rays*) solo cerca de la superficie y con sol; se atenúan con la profundidad |
| Iluminación artificial | Caída rápida con la distancia; *backscatter* (partículas iluminadas) si el foco está en el eje |
| Turbidez | Contraste y saturación caen con la distancia al sujeto; nada nítido a 30 m de distancia |
| Burbujas | Suben, se expanden al subir, salen del escape de la segunda etapa (lateral/abajo de la boca) y no de otros sitios |
| Superficie | Vista desde abajo: ventana de Snell (círculo de luz) y reflejo total fuera de ella |
| Flotabilidad | Buceador horizontal, aletas por encima del fondo, sin arrastrar consola ni latiguillos |
| Cabello y tejidos | Flotan con movimiento lento, no caen |

## 3. Tipos de agua de referencia

| Agua | Paleta | Ambiente |
|---|---|---|
| Mediterráneo | Azul intenso, luz clara, praderas de posidonia, coralígeno y gorgonias en paredes | Rocas, cuevas, pecios |
| Atlántico norte (Galicia, Cantábrico) | Verde-azulado, más turbidez, algas pardas | Bosques de laminarias, roca |
| Canarias | Azul oceánico, fondos volcánicos oscuros | Arcos, veriles, fauna atlántica subtropical |
| Tropical | Turquesa, arrecifes coralinos | Solo cuando la pieza trata de destinos tropicales |

## 4. Reglas de veracidad

1. **Escena genérica** (no nombra ni sugiere un lugar concreto): libertad creativa dentro de lo biológicamente plausible (especies que conviven, profundidad adecuada).
2. **Escena de lugar real**: solo especies, relieve y condiciones documentados en `KB-PUNTOS-ESPECIES` o el dossier. Preferir fotografía real; lo sintético se etiqueta.
3. **Producto de cliente**: fiel al producto real y bien usado.
4. **Personas**: solo personajes inventados o personas con consentimiento; rostros parcialmente ocultos por la máscara reducen riesgo de parecido accidental, pero no lo sustituyen.
5. **Prohibido** en *prompts*: nombres de fotógrafos o artistas vivos, marcas no autorizadas, personas reales.

## 5. Lista de artefactos submarinos (QA de DW-16)

**Bloqueantes**
- Regulador ausente de la boca bajo el agua, o segunda etapa sin latiguillo.
- Latiguillos que no conectan con la primera etapa o que atraviesan el cuerpo.
- Botella sin grifería o con dos primeras etapas imposibles.
- Máscara sin nariz cubierta; rostro deformado tras el cristal.
- Manos con dedos de más o fusionados; guantes que se funden con objetos.
- Fauna tocada, montada, sujetada o alimentada.
- Especie con anatomía incorrecta (aletas duplicadas, número incorrecto de brazos en pulpos, patrón de color de otra especie).
- Texto o logotipos inventados legibles.

**Mayores**
- Burbujas que bajan, salen de la nuca o de ningún sitio.
- Color incoherente con la profundidad y la fuente de luz.
- Buceador vertical "de pie" sobre el fondo o sobre el coral.
- Escala incoherente (nudibranquio del tamaño de un mero).
- Especies que no conviven en el mismo hábitat o profundidad.
- En vídeo: morphing entre fotogramas, peces que aparecen/desaparecen, aletas que atraviesan cuerpos.

**Menores**
- Partículas repetidas en patrón, ruido de *upscaling*, bordes duros de *inpainting*.

## 6. Catálogo de modelos y workflows

Gestionado por HUM-05 y HUM-02 en CWP/ComfyUI: cada entrada con licencia verificada, versión, uso permitido (imagen/vídeo/ilustración), y juego de pruebas de regresión (10 escenas de referencia).

## Notas relacionadas
- [[DW-04-verificador-cientifico-seguridad]]
- [[DW-05-director-arte-sintetico]]
- [[DW-06-productor-video-animacion]]
- [[DW-15-gestor-activos]]
- [[DW-16-control-calidad-visual]]
- [[SK-PROMPT-ESCENA-SUBACUATICA]]
- [[paquetes/subacuatico/paquete/04-conocimiento/01-glosario|01-glosario]]
- [[06-puntos-especies-referencia]]
- [[SOP-02-pieza-visual-sintetica]]
