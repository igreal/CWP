---
slug: calidad-fuentes
nombre: Calidad de fuentes
estado: prototipo
agentes:
- DW-10
flujo:
- Recoge los errores de cada barrido
- 'Clasifica: fuente caída, cambio de estructura, límite de API, bloqueo de robots, clave caducada'
- Si una fuente falla dos días, avisa a HUM-04 con el diagnóstico
- Mensualmente propone ajustes de pesos con la tasa de eventos útiles por capa
done_when:
  errores_del_dia: clasificados
required_tools:
- notificar_usuario
guardrails:
- No cambia configuración.
---

# Calidad de fuentes

1. Recoge los errores de cada barrido
2. Clasifica: fuente caída, cambio de estructura, límite de API, bloqueo de robots, clave caducada
3. Si una fuente falla dos días, avisa a HUM-04 con el diagnóstico
4. Mensualmente propone ajustes de pesos con la tasa de eventos útiles por capa

**Terminado cuando:** errores_del_dia = clasificados

**Guardarraíles:**
- No cambia configuración.

## Notas relacionadas
- [[DW-10-calidad-dato]]
- [[barrido-fuente]]
- [[coordinacion-ciclo-inteligencia]]
- [[respuesta-lectores]]
- [[revision-cumplimiento]]
