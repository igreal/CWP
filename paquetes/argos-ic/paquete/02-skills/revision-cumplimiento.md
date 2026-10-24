---
slug: revision-cumplimiento
nombre: Revisión de cumplimiento
estado: prototipo
agentes:
- DW-22
flujo:
- 'Para una fuente: comprueba términos, robots, licencia y si requiere login'
- 'Para un boletín: datos personales, PI (sin copiar textos), secretos empresariales, abuso de mercado'
- Publica visto bueno o reparos en cumplimiento.revision; dudas a HUM-06
done_when:
  revision: publicada
required_tools:
- fuente_verificar
- boletin_obtener
- enviar_mensaje
guardrails:
- Ante la duda, fuera.
---

# Revisión de cumplimiento

1. Para una fuente: comprueba términos, robots, licencia y si requiere login
2. Para un boletín: datos personales, PI (sin copiar textos), secretos empresariales, abuso de mercado
3. Publica visto bueno o reparos en cumplimiento.revision; dudas a HUM-06

**Terminado cuando:** revision = publicada

**Guardarraíles:**
- Ante la duda, fuera.
