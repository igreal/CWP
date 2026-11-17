---
slug: perfil-doctrina-competidor
nombre: Perfil y doctrina de competidor
estado: prototipo
agentes:
- DW-16
flujo:
- Lee la ficha y los eventos de 12 meses
- Actualiza objetivos, fortalezas, debilidades, patrón de precios y de respuesta
- Cita evidencias de cada rasgo
- Guarda con perfil_guardar y comunica los cambios de doctrina
done_when:
  perfil: guardado con evidencias
required_tools:
- entidad_ficha
- perfil_guardar
guardrails:
- Sin evidencia no hay rasgo.
---

# Perfil y doctrina de competidor

1. Lee la ficha y los eventos de 12 meses
2. Actualiza objetivos, fortalezas, debilidades, patrón de precios y de respuesta
3. Cita evidencias de cada rasgo
4. Guarda con perfil_guardar y comunica los cambios de doctrina

**Terminado cuando:** perfil = guardado con evidencias

**Guardarraíles:**
- Sin evidencia no hay rasgo.

## Notas relacionadas
- [[DW-16-perfilador-competidores]]
- [[analisis-semanal-sector]]
- [[battlecards]]
- [[deep-dive-trimestral]]
- [[respuesta-lectores]]
