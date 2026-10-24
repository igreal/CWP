---
slug: barrido-fuente
nombre: Barrido determinista de una capa de fuentes
estado: prototipo
agentes:
- DW-01
- DW-02
- DW-03
- DW-04
- DW-05
- DW-06
- DW-07
- DW-08
flujo:
- Ejecuta la tool *_barrido de su capa
- Si hay errores, los publica en el canal y avisa a DW-10
- Para cada evento nuevo con relevancia ≥ 0,5, lee el contexto si hace falta y aplica triaje-senales
done_when:
  barrido: ejecutado
  errores: notificados
required_tools: []
guardrails:
- No modifica la configuración de vigilancia.
- No accede a fuentes no permitidas.
---

# Barrido determinista de una capa de fuentes

1. Ejecuta la tool *_barrido de su capa
2. Si hay errores, los publica en el canal y avisa a DW-10
3. Para cada evento nuevo con relevancia ≥ 0,5, lee el contexto si hace falta y aplica triaje-senales

**Terminado cuando:** barrido = ejecutado; errores = notificados

**Guardarraíles:**
- No modifica la configuración de vigilancia.
- No accede a fuentes no permitidas.
