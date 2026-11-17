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
3. Para cada evento nuevo con relevancia ≥ 0,5, lee el contexto si hace falta y aplica [[triaje-senales]]

**Terminado cuando:** barrido = ejecutado; errores = notificados

**Guardarraíles:**
- No modifica la configuración de vigilancia.
- No accede a fuentes no permitidas.

## Notas relacionadas
- [[DW-01-vigia-web]]
- [[DW-02-vigia-corporativo]]
- [[DW-03-vigia-sector-publico]]
- [[DW-04-vigia-innovacion]]
- [[DW-05-vigia-talento]]
- [[DW-06-vigia-voz-cliente]]
- [[DW-07-vigia-medios]]
- [[DW-08-vigia-mercado]]
- [[DW-10-calidad-dato]]
- [[calidad-fuentes]]
- [[coordinacion-ciclo-inteligencia]]
- [[KB-MET-02-senales-y-relevancia]]
- [[SOP-04-alta-de-cliente-competidor-o-fuente]]
