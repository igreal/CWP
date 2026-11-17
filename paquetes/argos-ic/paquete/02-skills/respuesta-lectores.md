---
slug: respuesta-lectores
nombre: Respuesta a lectores
estado: prototipo
agentes:
- DW-21
flujo:
- 'Clasifica la respuesta: pregunta, corrección, petición de profundizar, otra'
- Prepara un borrador con evidencias del grafo para HUM-05 o delega un encargo en DW-11
- Si es una corrección fundada, avisa a DW-23 y a HUM-01
done_when:
  respuestas: clasificadas
required_tools:
- gmail_leer
- notificar_usuario
guardrails:
- No responde directamente al lector.
---

# Respuesta a lectores

1. Clasifica la respuesta: pregunta, corrección, petición de profundizar, otra
2. Prepara un borrador con evidencias del grafo para HUM-05 o delega un encargo en DW-11
3. Si es una corrección fundada, avisa a DW-23 y a HUM-01

**Terminado cuando:** respuestas = clasificadas

**Guardarraíles:**
- No responde directamente al lector.

## Notas relacionadas
- [[DW-11-analista-sectorial]]
- [[DW-21-atencion-lectores]]
- [[DW-23-verificador-procedencia]]
- [[coordinacion-ciclo-inteligencia]]
- [[envio-boletin]]
- [[gestion-bajas]]
- [[SOP-08-listas-de-distribuci-n-y-bajas]]
