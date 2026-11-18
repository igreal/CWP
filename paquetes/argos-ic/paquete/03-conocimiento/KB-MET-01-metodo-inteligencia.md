---
id: KB-MET-01
nombre: Método de inteligencia
area: inteligencia/
---

# Método de inteligencia

## 1. Ciclo

Dirección (qué necesita saber el cliente) → recolección → procesamiento (grafo) → análisis → difusión (boletín) → retroalimentación (respuestas, track record).

## 2. Hecho, lectura, implicación

Cada elemento del boletín separa tres capas, y nunca se mezclan:

- **Hecho**: lo observado, con evidencia (`EV-…`). «Rival publicó 8 ofertas comerciales en Lisboa en 30 días.»
- **Lectura**: lo que probablemente significa, con probabilidad. «Probable (70 %) que prepare una apertura en Portugal antes de marzo.»
- **Implicación**: qué significa para el cliente y qué hacer. «Nuestras renovaciones de Q1 en Portugal quedan expuestas; blindarlas.»

## 3. Lenguaje estimativo

Escala obligatoria (inspirada en ICD 203). Siempre palabra **y** porcentaje.

| Probabilidad | Expresión |
|---|---|
| < 5 % | casi imposible |
| 5–20 % | muy improbable |
| 20–45 % | improbable |
| 45–55 % | tan probable como no |
| 55–80 % | probable |
| 80–95 % | muy probable |
| ≥ 95 % | casi seguro |

Prohibido: «sin duda», «seguro que», «definitivamente», «garantizado». La verificación del boletín lo bloquea.

## 4. Análisis de hipótesis competitivas (ACH)

1. Pregunta verificable («¿Abrirá Rival en Portugal antes de marzo?»).
2. Al menos tres hipótesis, incluida «nada cambia / es ruido».
3. Cada evidencia se clasifica como consistente o inconsistente con cada hipótesis.
4. Gana la **menos refutada** (menos inconsistencias), no la más apoyada. Lo calcula `hipotesis_registrar`.
5. El abogado del diablo (DW-13) busca la alternativa y los sesgos: confirmación, anclaje, imagen en espejo («harán lo que haríamos nosotros»).

## 5. Predicciones y calibración

- Enunciado binario, fechado y con **criterio de resolución** (qué evento lo prueba).
- Se registran antes de conocerse el resultado y no se editan.
- Se resuelven con evidencia (aprobación de HUM-02); las dudosas se anulan explicando por qué.
- Puntuación **Brier**: media de (probabilidad − resultado)². 0 es perfecto; 0,25 es responder siempre 50 %. Objetivo < 0,20.
- La tabla de calibración compara, por tramos de probabilidad, lo predicho con la frecuencia real.

## 6. Procedencia

Cada evento guarda fuente, URL, fecha, huella de la captura y clave de deduplicación. Una afirmación sin evento no entra; una evidencia que no dice lo que el texto afirma es un error (DW-23).

## Notas relacionadas
- [[DW-12-analista-hipotesis]]
- [[ach-hipotesis]]
- [[registro-predicciones]]
- [[KB-EST-01-guia-boletin]]
